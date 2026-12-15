import asyncio
import logging
import time
import httpx

from prg_rag.core.config import DIRETORIO_BRONZE
from prg_rag.core.logging_config import configurar_logging
from prg_rag.ingestao.extratores.cops import extrair_arquivos_cops_para_bronze
from prg_rag.ingestao.extratores.cursos import extrair_arquivos_cursos_para_bronze
from prg_rag.ingestao.extratores.documentos import extrair_arquivos_documentos_para_bronze
from prg_rag.ingestao.extratores.servicos import extrair_arquivos_servicos_para_bronze

logger = logging.getLogger(__name__)


async def executar_async() -> None:
    """Descobre e baixa documentos estáticos filtrados por contexto a partir dos HTMLs da Bronze."""
    configurar_logging()
    inicio = time.perf_counter()

    async with httpx.AsyncClient(timeout=60.0) as cliente:
        resultados = await asyncio.gather(
            extrair_arquivos_documentos_para_bronze(diretorio_saida=DIRETORIO_BRONZE / "documentos", cliente=cliente),
            extrair_arquivos_cops_para_bronze(diretorio_saida=DIRETORIO_BRONZE / "cops", cliente=cliente),
            extrair_arquivos_servicos_para_bronze(diretorio_saida=DIRETORIO_BRONZE / "servicos", cliente=cliente),
            extrair_arquivos_cursos_para_bronze(diretorio_saida=DIRETORIO_BRONZE / "cursos", cliente=cliente),
        )

    total = sum(len(grupo) for grupo in resultados)
    duracao = time.perf_counter() - inicio
    logger.info("Coleta de arquivos por contexto concluída: %d documentos em %.2fs", total, duracao)


def executar() -> None:
    """Ponto de entrada síncrono para execução via CLI."""
    asyncio.run(executar_async())


if __name__ == "__main__":
    executar()
