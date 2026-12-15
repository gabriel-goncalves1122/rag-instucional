import asyncio
from datetime import datetime, timezone
import hashlib
import json
import logging
from pathlib import Path
import time
import httpx

from prg_rag.ingestao.comum.cliente_http import buscar_html_async
from prg_rag.modelos import MetadadosBronze

logger = logging.getLogger(__name__)


def escrever_atomico_bytes(destino: Path, conteudo: bytes) -> None:
    """Escreve bytes em arquivo temporário e substitui o destino de forma atômica."""
    temporario = destino.with_suffix(f"{destino.suffix}.tmp")
    temporario.write_bytes(conteudo)
    temporario.replace(destino)


def escrever_atomico_texto(destino: Path, conteudo: str) -> None:
    """Escreve texto UTF-8 em arquivo temporário e substitui o destino de forma atômica."""
    escrever_atomico_bytes(destino, conteudo.encode("utf-8"))


def carregar_proveniencia(arquivo_proveniencia: Path) -> list[MetadadosBronze]:
    """Carrega a lista de metadados de proveniência do dataset, se existir."""
    if not arquivo_proveniencia.exists():
        return []
    dados = json.loads(arquivo_proveniencia.read_text(encoding="utf-8"))
    return [MetadadosBronze.model_validate(item) for item in dados]


def salvar_proveniencia(arquivo_proveniencia: Path, registros: list[MetadadosBronze]) -> None:
    """Salva a lista de metadados de proveniência em JSON formatado atomicamente."""
    payload = json.dumps(
        [item.model_dump(mode="json") for item in registros],
        indent=2,
        ensure_ascii=False,
    )
    escrever_atomico_texto(arquivo_proveniencia, payload)


async def salvar_fontes_html_bronze(
    contexto: str,
    fontes: dict[str, str],
    diretorio_saida: Path,
    cliente: httpx.AsyncClient,
    max_concorrencia: int = 5,
) -> list[MetadadosBronze]:
    """Baixa páginas HTML em paralelo, salvando versão vigente e 1 proveniencia.json por dataset."""
    inicio = time.perf_counter()
    diretorio_saida.mkdir(parents=True, exist_ok=True)
    arquivo_proveniencia = diretorio_saida / f"{contexto}__proveniencia.json"

    registros = carregar_proveniencia(arquivo_proveniencia)
    ultimos = {item.slug: item for item in registros}

    semaforo = asyncio.Semaphore(max_concorrencia)
    tarefas = [buscar_html_async(cliente=cliente, url=url, semaforo=semaforo) for url in fontes.values()]
    resultados = await asyncio.gather(*tarefas)

    coletados: list[MetadadosBronze] = []
    atualizados = 0
    inalterados = 0

    for (slug, url), resultado in zip(fontes.items(), resultados, strict=True):
        sha256 = hashlib.sha256(resultado.conteudo).hexdigest()
        ultimo = ultimos.get(slug)

        if ultimo is not None and ultimo.sha256 == sha256 and Path(ultimo.caminho_html).exists():
            inalterados += 1
            coletados.append(ultimo)
            continue

        arquivo_html = diretorio_saida / f"{contexto}__{slug}.html"
        escrever_atomico_bytes(arquivo_html, resultado.conteudo)

        metadados = MetadadosBronze(
            contexto=contexto,
            slug=slug,
            url=url,
            status_code=resultado.status_code,
            sha256=sha256,
            coletado_em_utc=datetime.now(timezone.utc),
            caminho_html=arquivo_html.as_posix(),
        )
        registros.append(metadados)
        atualizados += 1
        coletados.append(metadados)

    if atualizados > 0 or not arquivo_proveniencia.exists():
        salvar_proveniencia(arquivo_proveniencia, registros)

    duracao = time.perf_counter() - inicio
    logger.info(
        "[%s] %d páginas (%d atualizadas, %d inalteradas) em %.2fs -> %s",
        contexto,
        len(coletados),
        atualizados,
        inalterados,
        duracao,
        diretorio_saida,
    )
    return coletados
