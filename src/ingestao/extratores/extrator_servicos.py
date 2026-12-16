from pathlib import Path
import httpx

from ingestao.comum.descoberta_documentos import (
    descobrir_documentos_do_diretorio,
    salvar_documentos_bronze,
)
from ingestao.comum.escritor_bronze import salvar_fontes_html_bronze
from core.modelos import MetadadosBronze

FONTES_SERVICOS: dict[str, str] = {
    "servicos-aos-discentes": "https://prg.unifei.edu.br/servicos-aos-discentes/",
    "requerimentos": "https://prg.unifei.edu.br/requerimentos/",
    "ajuste-de-matricula": "https://prg.unifei.edu.br/cpaa/ajuste-de-matricula/",
    "suspensao-programa": "https://prg.unifei.edu.br/cra/suspensao-do-programa-de-graduacao/",
    "desligamento": "https://prg.unifei.edu.br/desligamento/",
    "colacao": "https://prg.unifei.edu.br/cra/colacao/",
    "diplomas": "https://prg.unifei.edu.br/cra/diplomas/",
    "solicitacao-documentos-itajuba": "https://prg.unifei.edu.br/cra/solicitacao-de-documentos-itajuba/",
    "regime-exercicios-domiciliares": "https://prg.unifei.edu.br/regime-de-exercicios-domiciliares/",
    "estagios": "https://prg.unifei.edu.br/cceae/estagios/",
    "ex-alunos": "https://prg.unifei.edu.br/cceae/servicos-aos-ex-alunos/",
    "projetos-prg": "https://prg.unifei.edu.br/projetos-prg/",
    "seguro": "https://prg.unifei.edu.br/seguro/",
    "softwares-institucionais": "https://prg.unifei.edu.br/softwares-institucionais/",
    "restaurante-universitario": "https://prg.unifei.edu.br/restaurante-universitario/",
    "colacao-oficial": "https://prg.unifei.edu.br/cra/colacao-de-grau-oficial/",
    "colacao-extraordinaria": "https://prg.unifei.edu.br/cra/colacao-de-grau-extraordinaria/",
    "diploma-1-via": "https://prg.unifei.edu.br/cra/1-via-de-diploma/",
    "diploma-2-via": "https://prg.unifei.edu.br/cra/2a-via-diploma/",
    "diploma-revalidacao": "https://prg.unifei.edu.br/cra/revalidacao-de-diploma/",
    "pet": "https://prg.unifei.edu.br/pet/",
}


async def extrair_servicos_para_bronze(
    diretorio_saida: Path,
    cliente: httpx.AsyncClient,
    fontes: dict[str, str] | None = None,
) -> list[MetadadosBronze]:
    """Baixa as páginas de serviços e solicitações aos discentes para a camada Bronze."""
    return await salvar_fontes_html_bronze(
        contexto="servicos",
        fontes=fontes or FONTES_SERVICOS,
        diretorio_saida=diretorio_saida,
        cliente=cliente,
    )


async def extrair_arquivos_servicos_para_bronze(
    diretorio_saida: Path,
    cliente: httpx.AsyncClient,
) -> list[MetadadosBronze]:
    """Descobre e baixa instruções normativas, modelos de requerimentos e calendários."""
    fontes = descobrir_documentos_do_diretorio(diretorio_saida)
    return await salvar_documentos_bronze(
        contexto="servicos",
        fontes=fontes,
        diretorio_saida=diretorio_saida,
        cliente=cliente,
    )
