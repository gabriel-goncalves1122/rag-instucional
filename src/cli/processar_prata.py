import logging
import time

from core.config import DIRETORIO_BRONZE, DIRETORIO_PRATA
from core.logging_config import configurar_logging
from processamento.prata_cursos import processar_cursos_para_prata
from processamento.prata_documentos import processar_documentos_para_prata
from processamento.prata_html import (
    processar_faqs_para_prata,
    processar_paginas_para_prata,
)
from processamento.prata_tutoriais import processar_tutoriais_para_prata

logger = logging.getLogger(__name__)


def executar() -> None:
    """Executa o processamento completo da camada Prata (HTMLs, Documentos e Tutoriais OCR)."""
    configurar_logging()
    inicio = time.perf_counter()

    chunks_faqs = processar_faqs_para_prata(DIRETORIO_BRONZE, DIRETORIO_PRATA)
    chunks_paginas = processar_paginas_para_prata(DIRETORIO_BRONZE, DIRETORIO_PRATA)
    chunks_docs = processar_documentos_para_prata(DIRETORIO_BRONZE, DIRETORIO_PRATA)
    chunks_tutoriais = processar_tutoriais_para_prata(DIRETORIO_BRONZE, DIRETORIO_PRATA)
    cursos = processar_cursos_para_prata(DIRETORIO_BRONZE, DIRETORIO_PRATA)

    total = len(chunks_faqs) + len(chunks_paginas) + len(chunks_docs) + len(chunks_tutoriais)
    logger.info("Camada Prata concluída: %d chunks e %d cursos gerados em %.2fs", total, len(cursos), time.perf_counter() - inicio)


if __name__ == "__main__":
    executar()
