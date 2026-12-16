from pathlib import Path
import httpx

from ingestao.comum.descoberta_documentos import (
    descobrir_documentos_do_diretorio,
    salvar_documentos_bronze,
)
from ingestao.comum.escritor_bronze import salvar_fontes_html_bronze
from core.modelos import MetadadosBronze

FONTES_COPS: dict[str, str] = {
    "cops": "https://prg.unifei.edu.br/cops/",
    "sisu-2027": "https://prg.unifei.edu.br/cops/sisu-2027/",
    "vestibular-2027": "https://prg.unifei.edu.br/cops/vestibular-2027/",
    "seriado": "https://prg.unifei.edu.br/cops/seriado/",
    "seriado-2025-2027": "https://prg.unifei.edu.br/cops/seriado/trienio-2025-2027/etapas/",
    "seriado-2026-2028": "https://prg.unifei.edu.br/cops/seriado/trienio-2026-2028/etapas/",
    "transferencia-2027-1": "https://prg.unifei.edu.br/cops/transferencia-2027-1/",
    "candidato-vaga-nota-de-corte": "https://prg.unifei.edu.br/cops/candidato-vaga-nota-de-corte/",
    "candidato-vaga-nota-de-corte-anos-anteriores": "https://prg.unifei.edu.br/cops/candidato-vaga-e-nota-de-corte-anos-anteriores/",
}


async def extrair_cops_para_bronze(
    diretorio_saida: Path,
    cliente: httpx.AsyncClient,
    fontes: dict[str, str] | None = None,
) -> list[MetadadosBronze]:
    """Baixa as páginas de processos seletivos (COPS) para a camada Bronze."""
    return await salvar_fontes_html_bronze(
        contexto="cops",
        fontes=fontes or FONTES_COPS,
        diretorio_saida=diretorio_saida,
        cliente=cliente,
    )


async def extrair_arquivos_cops_para_bronze(
    diretorio_saida: Path,
    cliente: httpx.AsyncClient,
) -> list[MetadadosBronze]:
    """Descobre e baixa editais, portarias e notas de corte (sem provas/gabaritos/resultados)."""
    fontes = descobrir_documentos_do_diretorio(diretorio_saida)
    return await salvar_documentos_bronze(
        contexto="cops",
        fontes=fontes,
        diretorio_saida=diretorio_saida,
        cliente=cliente,
    )
