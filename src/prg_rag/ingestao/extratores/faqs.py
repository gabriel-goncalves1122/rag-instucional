from pathlib import Path
import httpx

from prg_rag.ingestao.comum.escritor_bronze import salvar_fontes_html_bronze
from prg_rag.modelos import MetadadosBronze

FONTES_FAQS: dict[str, str] = {
    "faq_ingressantes": "https://prg.unifei.edu.br/faq_ingressantes/",
    "faq-documentacao-para-matricula": "https://prg.unifei.edu.br/faq-documentacao-para-matricula/",
    "faq-sisu": "https://prg.unifei.edu.br/faq-sisu/",
    "faq-opcoes-de-ingresso": "https://prg.unifei.edu.br/cops/faq-opcoes-de-ingresso/",
    "perguntas-frequentes-cra": "https://prg.unifei.edu.br/cra/perguntas-frequentes-cra/",
    "faq_heteroidentificacao": "https://prg.unifei.edu.br/faq_heteroidentificacao/",
    "faq_pessoas_com_deficiencia": "https://prg.unifei.edu.br/faq_pessoas_com_deficiencia/",
    "faq_comprovacao_renda": "https://prg.unifei.edu.br/faq_comprovacao_renda/",
}


async def extrair_faqs_para_bronze(
    diretorio_saida: Path,
    cliente: httpx.AsyncClient,
    fontes: dict[str, str] | None = None,
) -> list[MetadadosBronze]:
    """Baixa as páginas de FAQ para a camada Bronze."""
    return await salvar_fontes_html_bronze(
        contexto="faqs",
        fontes=fontes or FONTES_FAQS,
        diretorio_saida=diretorio_saida,
        cliente=cliente,
    )
