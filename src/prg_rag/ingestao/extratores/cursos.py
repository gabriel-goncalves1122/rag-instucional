from pathlib import Path
import re
import httpx

from prg_rag.ingestao.comum.descoberta_documentos import (
    descobrir_documentos_do_diretorio,
    salvar_documentos_bronze,
)
from prg_rag.ingestao.comum.escritor_bronze import salvar_fontes_html_bronze
from prg_rag.modelos import MetadadosBronze

FONTES_CURSOS: dict[str, str] = {
    "cursos-itajuba": "https://prg.unifei.edu.br/cursos/cursos-itajuba/",
    "cursos-itabira": "https://prg.unifei.edu.br/cursos/cursos-itabira/",
    "cursos-pouso-alegre": "https://prg.unifei.edu.br/cursos/cursos-pouso-alegre/",
    "cursos-distancia": "https://prg.unifei.edu.br/cursos/cursos-distancia/",
    "cursos-semipresencial": "https://prg.unifei.edu.br/cursos/cursos-semipresencial/",
}

_PADRAO_LINK_CURSO = re.compile(r"https://prg\.unifei\.edu\.br/cursos/([a-z0-9-]+)/?")
_SLUGS_LISTAGEM = set(FONTES_CURSOS.keys())


def extrair_links_cursos(html: str) -> dict[str, str]:
    """Extrai slugs e URLs de cursos individuais a partir do HTML de uma listagem."""
    links: dict[str, str] = {}
    for slug in _PADRAO_LINK_CURSO.findall(html):
        if slug not in _SLUGS_LISTAGEM and slug not in links:
            links[slug] = f"https://prg.unifei.edu.br/cursos/{slug}/"
    return links


async def extrair_cursos_para_bronze(
    diretorio_saida: Path,
    cliente: httpx.AsyncClient,
    fontes: dict[str, str] | None = None,
) -> list[MetadadosBronze]:
    """Baixa as listagens de cursos e as páginas individuais de cada curso."""
    indices = await salvar_fontes_html_bronze(
        contexto="cursos",
        fontes=fontes or FONTES_CURSOS,
        diretorio_saida=diretorio_saida,
        cliente=cliente,
    )

    links_individuais: dict[str, str] = {}
    for item in indices:
        html = Path(item.caminho_html).read_text(encoding="utf-8", errors="ignore")
        links_individuais.update(extrair_links_cursos(html))

    if not links_individuais:
        return indices

    individuais = await salvar_fontes_html_bronze(
        contexto="cursos_individuais",
        fontes=links_individuais,
        diretorio_saida=diretorio_saida,
        cliente=cliente,
    )
    return [*indices, *individuais]


async def extrair_arquivos_cursos_para_bronze(
    diretorio_saida: Path,
    cliente: httpx.AsyncClient,
) -> list[MetadadosBronze]:
    """Descobre e baixa atos de criação e portarias referenciados nas páginas de cursos."""
    fontes = descobrir_documentos_do_diretorio(diretorio_saida)
    return await salvar_documentos_bronze(
        contexto="cursos",
        fontes=fontes,
        diretorio_saida=diretorio_saida,
        cliente=cliente,
    )
