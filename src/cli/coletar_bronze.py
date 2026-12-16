import asyncio
import logging
import time
import httpx

from core.config import DIRETORIO_BRONZE
from core.logging_config import configurar_logging
from ingestao.comum.cliente_http import criar_contexto_ssl_unifei
from ingestao.extratores.extrator_cops import extrair_cops_para_bronze
from ingestao.extratores.extrator_cursos import extrair_cursos_para_bronze
from ingestao.extratores.extrator_documentos import extrair_documentos_para_bronze
from ingestao.extratores.extrator_faqs import extrair_faqs_para_bronze
from ingestao.extratores.extrator_institucional import extrair_institucional_para_bronze
from ingestao.extratores.extrator_servicos import extrair_servicos_para_bronze
from ingestao.extratores.extrator_tutoriais import extrair_tutoriais_para_bronze

logger = logging.getLogger(__name__)


async def executar_async() -> None:
    """Executa a coleta bruta assíncrona de todos os contextos HTML para data/bronze."""
    configurar_logging()
    inicio = time.perf_counter()

    async with httpx.AsyncClient(timeout=30.0, verify=criar_contexto_ssl_unifei()) as cliente:
        resultados = await asyncio.gather(
            extrair_faqs_para_bronze(diretorio_saida=DIRETORIO_BRONZE / "faqs", cliente=cliente),
            extrair_cursos_para_bronze(diretorio_saida=DIRETORIO_BRONZE / "cursos", cliente=cliente),
            extrair_documentos_para_bronze(diretorio_saida=DIRETORIO_BRONZE / "documentos", cliente=cliente),
            extrair_cops_para_bronze(diretorio_saida=DIRETORIO_BRONZE / "cops", cliente=cliente),
            extrair_servicos_para_bronze(diretorio_saida=DIRETORIO_BRONZE / "servicos", cliente=cliente),
            extrair_tutoriais_para_bronze(diretorio_saida=DIRETORIO_BRONZE / "tutoriais", cliente=cliente),
            extrair_institucional_para_bronze(diretorio_saida=DIRETORIO_BRONZE / "institucional", cliente=cliente),
        )

    total = sum(len(grupo) for grupo in resultados)
    duracao = time.perf_counter() - inicio
    logger.info("Coleta Bronze HTML concluída: %d páginas processadas em %.2fs", total, duracao)


def executar() -> None:
    """Ponto de entrada síncrono para execução via CLI."""
    asyncio.run(executar_async())


if __name__ == "__main__":
    executar()
