import logging
from pathlib import Path
import re
import time

from bs4 import BeautifulSoup

from core.modelos import CursoEstruturado
from ingestao.comum.escritor_bronze import carregar_proveniencia, escrever_atomico_texto
from processamento.limpeza_html import extrair_texto_principal, extrair_titulo_pagina, inferir_campus

logger = logging.getLogger(__name__)


def _extrair_campo_por_rotulo(linhas: list[str], rotulo: str) -> str:
    rotulo_lower = rotulo.lower()
    for i, linha in enumerate(linhas):
        if rotulo_lower in linha.lower() and i + 1 < len(linhas):
            valor = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", linhas[i + 1]).strip()
            return valor
    return ""


def extrair_curso_estruturado(html: str, slug: str, url_curso: str) -> CursoEstruturado:
    """Extrai campos estruturados de uma página individual de curso da UNIFEI."""
    soup = BeautifulSoup(html, "lxml")
    titulo = extrair_titulo_pagina(soup)
    texto, links = extrair_texto_principal(soup)
    linhas = [l.strip() for l in texto.splitlines() if l.strip()]

    nome = re.sub(r"\s*[-–]\s*Campus\s+.*$", "", titulo, flags=re.I).strip() or titulo
    campus = inferir_campus(slug, titulo, "cursos_individuais")

    url_ppc = next((u for u in links if "sigaa.unifei.edu.br" in u.lower()), "")
    url_emec = next((u for u in links if "emec.mec.gov.br" in u.lower()), "")
    email_match = re.search(r"[\w.+-]+@unifei\.edu\.br", texto, re.I)

    return CursoEstruturado(
        slug=slug,
        nome=nome,
        campus=campus,
        unidade_academica=_extrair_campo_por_rotulo(linhas, "Unidade Acadêmica Responsável"),
        coordenador=_extrair_campo_por_rotulo(linhas, "Coordenador"),
        duracao=_extrair_campo_por_rotulo(linhas, "Duração padrão"),
        turno=_extrair_campo_por_rotulo(linhas, "Turno"),
        email=email_match.group(0) if email_match else "",
        url_curso=url_curso,
        url_ppc_sigaa=url_ppc,
        url_emec=url_emec,
    )


def processar_cursos_para_prata(diretorio_bronze: Path, diretorio_prata: Path) -> list[CursoEstruturado]:
    """Extrai os 49 cursos individuais para data/prata/cursos/cursos_estruturados.jsonl."""
    inicio = time.perf_counter()
    prov_file = diretorio_bronze / "cursos" / "cursos_individuais__proveniencia.json"
    if not prov_file.exists():
        return []

    itens = carregar_proveniencia(prov_file)
    ultimos = {item.slug: item for item in itens}
    cursos: list[CursoEstruturado] = []

    for meta in ultimos.values():
        caminho = Path(meta.caminho_html)
        if not caminho.exists():
            continue
        html = caminho.read_text(encoding="utf-8", errors="ignore")
        cursos.append(extrair_curso_estruturado(html, meta.slug, str(meta.url)))

    destino = diretorio_prata / "cursos" / "cursos_estruturados.jsonl"
    destino.parent.mkdir(parents=True, exist_ok=True)
    conteudo = "\n".join(c.model_dump_json() for c in cursos)
    if conteudo:
        conteudo += "\n"
    escrever_atomico_texto(destino, conteudo)

    logger.info("[prata:cursos] %d cursos estruturados (%.2fs) -> %s", len(cursos), time.perf_counter() - inicio, destino)
    return cursos
