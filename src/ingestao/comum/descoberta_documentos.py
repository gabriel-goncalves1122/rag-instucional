import asyncio
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import logging
from pathlib import Path
import re
import time
import unicodedata
import httpx

from ingestao.comum.escritor_bronze import (
    carregar_proveniencia,
    escrever_atomico_bytes,
    salvar_proveniencia,
)
from core.modelos import MetadadosBronze

logger = logging.getLogger(__name__)

_DOMINIOS_DOCUMENTOS = (
    "owncloud.unifei.edu.br",
    "drive.unifei.edu.br",
    "drive.google.com/file/",
    "docs.google.com/document/",
    "atosnormativos.unifei.edu.br",
)

_TERMOS_EXCLUIDOS = (
    "resultado",
    "gabarito",
    "caderno de prova",
    "prova",
    "local de prova",
    "convocad",
    "homologacao",
    "inscricoes",
    "isencao",
    "relatorio anual",
    "pesquisa de egresso",
)

_PADRAO_GDRIVE = re.compile(r"https://drive\.google\.com/file/d/([^/]+)")
_PADRAO_GDOCS = re.compile(r"https://docs\.google\.com/document/d/([^/]+)")


def _normalizar_texto(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", sem_acento).strip().lower()


def _gerar_slug(texto: str, url: str) -> str:
    base = _normalizar_texto(texto) or _normalizar_texto(url.rstrip("/").split("/")[-1])
    slug = re.sub(r"[^a-z0-9]+", "-", base).strip("-")
    return slug[:70] or hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]


class _ColetorLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._href_atual: str | None = None
        self._texto_atual: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self._href_atual = href
                self._texto_atual = []

    def handle_data(self, data: str) -> None:
        if self._href_atual is not None:
            self._texto_atual.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href_atual is not None:
            self.links.append(("".join(self._texto_atual).strip(), self._href_atual.strip()))
            self._href_atual = None
            self._texto_atual = []


def _eh_pagina_login(conteudo: bytes) -> bool:
    """Detecta telas de login (ex.: Google Drive) retornadas como HTML em links restritos."""
    amostra = conteudo[:8192].decode("utf-8", errors="ignore").lower()
    marcadores = (
        "sign in - google accounts",
        "sign in to continue to google drive",
        "fazer login para continuar",
        "accounts.google.com/v3/signin",
    )
    return any(m in amostra for m in marcadores)


def extrair_links_documentos_filtrados(html: str) -> dict[str, str]:
    """Extrai links de documentos estáticos de um HTML, excluindo resultados/provas/gabaritos."""
    parser = _ColetorLinks()
    parser.feed(html)

    encontrados: dict[str, str] = {}
    urls_vistas: set[str] = set()

    for texto, url in parser.links:
        url_limpa = url.strip()
        if not url_limpa.startswith("http") or url_limpa in urls_vistas:
            continue

        url_lower = url_limpa.lower()
        if "accounts.google.com" in url_lower:
            continue
        eh_documento = any(dom in url_lower for dom in _DOMINIOS_DOCUMENTOS) or url_lower.endswith((".pdf", ".docx", ".doc"))
        if not eh_documento:
            continue

        texto_norm = _normalizar_texto(f"{texto} {url_limpa}")
        if any(termo in texto_norm for termo in _TERMOS_EXCLUIDOS):
            continue

        urls_vistas.add(url_limpa)
        slug = _gerar_slug(texto, url_limpa)
        while slug in encontrados:
            slug = f"{slug[:62]}-{hashlib.sha1(url_limpa.encode('utf-8')).hexdigest()[:6]}"
        encontrados[slug] = url_limpa

    return encontrados


def normalizar_url_download(url: str) -> str:
    """Converte links de visualização (OwnCloud, Drive, Google Docs) em URLs de download direto."""
    limpa = url.strip().rstrip("/")
    if "owncloud.unifei.edu.br/index.php/s/" in limpa or "drive.unifei.edu.br/index.php/s/" in limpa:
        return limpa if limpa.endswith("/download") else f"{limpa}/download"
    if m := _PADRAO_GDRIVE.match(limpa):
        return f"https://drive.google.com/uc?export=download&id={m.group(1)}"
    if m := _PADRAO_GDOCS.match(limpa):
        return f"https://docs.google.com/document/d/{m.group(1)}/export?format=pdf"
    return url


def detectar_extensao(content_disposition: str | None, content_type: str | None) -> str:
    """Infere a extensão do arquivo a partir dos cabeçalhos HTTP."""
    if content_disposition:
        if m := re.search(r'filename="?[^";]*(\.[a-zA-Z0-9]+)"?', content_disposition):
            return m.group(1).lower()
    if content_type:
        ct = content_type.lower()
        if "pdf" in ct:
            return ".pdf"
        if "wordprocessingml" in ct:
            return ".docx"
        if "msword" in ct:
            return ".doc"
        if "html" in ct:
            return ".html"
        if "text/plain" in ct:
            return ".txt"
    return ".bin"


async def _baixar_um(
    cliente: httpx.AsyncClient,
    slug: str,
    url: str,
    semaforo: asyncio.Semaphore,
) -> tuple[str, str, httpx.Response | None]:
    url_download = normalizar_url_download(url)
    async with semaforo:
        try:
            resp = await cliente.get(url_download, follow_redirects=True)
            resp.raise_for_status()
            return slug, url, resp
        except Exception as exc:
            logger.warning("[arquivos] Falha ao baixar %s (%s): %s", slug, url_download, exc)
            return slug, url, None


async def salvar_documentos_bronze(
    contexto: str,
    fontes: dict[str, str],
    diretorio_saida: Path,
    cliente: httpx.AsyncClient,
    max_concorrencia: int = 5,
) -> list[MetadadosBronze]:
    """Baixa documentos externos de um contexto com idempotência SHA-256 e tolerância a falhas."""
    if not fontes:
        return []

    inicio = time.perf_counter()
    diretorio_saida.mkdir(parents=True, exist_ok=True)
    arquivo_proveniencia = diretorio_saida / f"{contexto}_arquivos__proveniencia.json"

    registros = carregar_proveniencia(arquivo_proveniencia)
    ultimos = {item.slug: item for item in registros}

    semaforo = asyncio.Semaphore(max_concorrencia)
    respostas = await asyncio.gather(
        *[_baixar_um(cliente, slug, url, semaforo) for slug, url in fontes.items()]
    )

    coletados: list[MetadadosBronze] = []
    atualizados = 0
    inalterados = 0
    falhas = 0

    for slug, url, resp in respostas:
        if resp is None:
            falhas += 1
            continue

        sha256 = hashlib.sha256(resp.content).hexdigest()
        ultimo = ultimos.get(slug)
        if ultimo is not None and ultimo.sha256 == sha256 and Path(ultimo.caminho_html).exists():
            inalterados += 1
            coletados.append(ultimo)
            continue

        ext = detectar_extensao(resp.headers.get("content-disposition"), resp.headers.get("content-type"))
        if ext == ".html" and _eh_pagina_login(resp.content):
            logger.warning("[%s_arquivos] Ignorando tela de login/autenticação para %s (%s)", contexto, slug, url)
            falhas += 1
            continue
        arquivo_destino = diretorio_saida / f"{contexto}_doc__{slug}{ext}"
        escrever_atomico_bytes(arquivo_destino, resp.content)

        metadados = MetadadosBronze(
            contexto=f"{contexto}_arquivos",
            slug=slug,
            url=url,
            status_code=resp.status_code,
            sha256=sha256,
            coletado_em_utc=datetime.now(timezone.utc),
            caminho_html=arquivo_destino.as_posix(),
        )
        registros.append(metadados)
        atualizados += 1
        coletados.append(metadados)

    if atualizados > 0 or not arquivo_proveniencia.exists():
        salvar_proveniencia(arquivo_proveniencia, registros)

    duracao = time.perf_counter() - inicio
    logger.info(
        "[%s_arquivos] %d/%d baixados (%d atualizados, %d inalterados, %d falhas) em %.2fs -> %s",
        contexto,
        len(coletados),
        len(fontes),
        atualizados,
        inalterados,
        falhas,
        duracao,
        diretorio_saida,
    )
    return coletados


def descobrir_documentos_do_diretorio(diretorio_contexto: Path) -> dict[str, str]:
    """Lê todos os HTMLs salvos de um contexto e extrai links de documentos filtrados."""
    links: dict[str, str] = {}
    for arquivo_html in sorted(diretorio_contexto.glob("*.html")):
        html = arquivo_html.read_text(encoding="utf-8", errors="ignore")
        links.update(extrair_links_documentos_filtrados(html))
    return links
