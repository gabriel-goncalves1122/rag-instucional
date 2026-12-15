from pathlib import Path
import httpx

from prg_rag.ingestao.comum.escritor_bronze import salvar_fontes_html_bronze
from prg_rag.modelos import MetadadosBronze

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
}


async def extrair_institucional_para_bronze(
    diretorio_saida: Path,
    cliente: httpx.AsyncClient,
    fontes: dict[str, str] | None = None,
) -> list[MetadadosBronze]:
    """Baixa as páginas institucionais e de contatos dos setores da PRG para a camada Bronze."""
    return await salvar_fontes_html_bronze(
        contexto="institucional",
        fontes=fontes or FONTES_INSTITUCIONAL,
        diretorio_saida=diretorio_saida,
        cliente=cliente,
    )
