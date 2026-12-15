from pathlib import Path
import httpx

from prg_rag.ingestao.comum.escritor_bronze import salvar_fontes_html_bronze
from prg_rag.modelos import MetadadosBronze

FONTES_TUTORIAIS: dict[str, str] = {
    "tutoriais-unifei": "https://prg.unifei.edu.br/tutoriais-unifei/",
    "matricula-veteranos": "https://prg.unifei.edu.br/tutoriais-unifei/matricula-veteranos/",
    "acesso-email-institucional": "https://prg.unifei.edu.br/tutoriais-unifei/acesso-ao-email-institucional/",
    "cadastro-no-sigaa": "https://prg.unifei.edu.br/tutoriais-unifei/cadastro-no-sigaa/",
    "cadastro-no-sigaa-celular": "https://prg.unifei.edu.br/tutoriais-unifei/cadastro-no-sigaa-pelo-celular/",
}


async def extrair_tutoriais_para_bronze(
    diretorio_saida: Path,
    cliente: httpx.AsyncClient,
    fontes: dict[str, str] | None = None,
) -> list[MetadadosBronze]:
    """Baixa as páginas de tutoriais da PRG para a camada Bronze."""
    return await salvar_fontes_html_bronze(
        contexto="tutoriais",
        fontes=fontes or FONTES_TUTORIAIS,
        diretorio_saida=diretorio_saida,
        cliente=cliente,
    )
