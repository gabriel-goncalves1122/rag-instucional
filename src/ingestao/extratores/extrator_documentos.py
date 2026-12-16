from pathlib import Path
import httpx

from ingestao.comum.descoberta_documentos import (
    descobrir_documentos_do_diretorio,
    salvar_documentos_bronze,
)
from ingestao.comum.escritor_bronze import salvar_fontes_html_bronze
from core.modelos import MetadadosBronze

FONTES_DOCUMENTOS: dict[str, str] = {
    "documentos": "https://prg.unifei.edu.br/documentos/",
}


async def extrair_documentos_para_bronze(
    diretorio_saida: Path,
    cliente: httpx.AsyncClient,
    fontes: dict[str, str] | None = None,
) -> list[MetadadosBronze]:
    """Baixa a página de documentos normativos da PRG para a camada Bronze."""
    return await salvar_fontes_html_bronze(
        contexto="documentos",
        fontes=fontes or FONTES_DOCUMENTOS,
        diretorio_saida=diretorio_saida,
        cliente=cliente,
    )


async def extrair_arquivos_documentos_para_bronze(
    diretorio_saida: Path,
    cliente: httpx.AsyncClient,
) -> list[MetadadosBronze]:
    """Descobre e baixa as normas e resoluções oficiais de /documentos/ (incluindo anexos de atos normativos)."""
    fontes = descobrir_documentos_do_diretorio(diretorio_saida)
    coletados = await salvar_documentos_bronze(
        contexto="documentos",
        fontes=fontes,
        diretorio_saida=diretorio_saida,
        cliente=cliente,
    )
    urls_ja_processadas = set(fontes.values())
    fontes_anexos = {
        slug: url
        for slug, url in descobrir_documentos_do_diretorio(diretorio_saida).items()
        if slug not in fontes and url not in urls_ja_processadas
    }
    if fontes_anexos:
        extras = await salvar_documentos_bronze(
            contexto="documentos",
            fontes=fontes_anexos,
            diretorio_saida=diretorio_saida,
            cliente=cliente,
        )
        coletados = [*coletados, *extras]
    return coletados
