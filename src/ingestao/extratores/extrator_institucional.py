from pathlib import Path
import httpx

from ingestao.comum.descoberta_documentos import (
    descobrir_documentos_do_diretorio,
    salvar_documentos_bronze,
)
from ingestao.comum.escritor_bronze import salvar_fontes_html_bronze
from core.modelos import MetadadosBronze

FONTES_INSTITUCIONAL: dict[str, str] = {
    "quem_somos": "https://prg.unifei.edu.br/quem_somos/",
    "dgqe": "https://prg.unifei.edu.br/dgqe/",
    "cpaa": "https://prg.unifei.edu.br/cpaa/",
    "cra": "https://prg.unifei.edu.br/cra/",
    "dpap": "https://prg.unifei.edu.br/dpap/",
    "cceae": "https://prg.unifei.edu.br/cceae/",
    "deg": "https://prg.unifei.edu.br/deg/",
    "caai": "https://prg.unifei.edu.br/deg/caai/",
    "crai": "https://prg.unifei.edu.br/deg/crai/",
    "calendarios": "https://unifei.edu.br/institucional/calendarios/",
    "prape": "https://prape.unifei.edu.br/",
    "prape-assistencia-prioritaria": "https://prape.unifei.edu.br/assistencia-prioritaria",
    "prape-apoio-psicologico": "https://prape.unifei.edu.br/apoio-psicologico/",
    "prape-ru": "https://prape.unifei.edu.br/ru/",
    "prape-ru-itajuba": "https://prape.unifei.edu.br/ru/itajuba/",
    "prape-ru-itabira": "https://prape.unifei.edu.br/ru/itabira/",
    "biblioteca-bim": "https://bim.unifei.edu.br/",
}


async def extrair_institucional_para_bronze(
    diretorio_saida: Path,
    cliente: httpx.AsyncClient,
    fontes: dict[str, str] | None = None,
) -> list[MetadadosBronze]:
    """Baixa as páginas institucionais, calendários e contatos dos setores para a camada Bronze."""
    return await salvar_fontes_html_bronze(
        contexto="institucional",
        fontes=fontes or FONTES_INSTITUCIONAL,
        diretorio_saida=diretorio_saida,
        cliente=cliente,
    )


async def extrair_arquivos_institucional_para_bronze(
    diretorio_saida: Path,
    cliente: httpx.AsyncClient,
) -> list[MetadadosBronze]:
    """Descobre e baixa documentos de calendários acadêmicos e atos institucionais."""
    fontes = descobrir_documentos_do_diretorio(diretorio_saida)
    return await salvar_documentos_bronze(
        contexto="institucional",
        fontes=fontes,
        diretorio_saida=diretorio_saida,
        cliente=cliente,
    )
