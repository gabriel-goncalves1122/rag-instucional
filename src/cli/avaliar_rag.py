import json
import logging
from pathlib import Path
import time

from core.config import (
    CAMINHO_BANCO_OURO,
    DIMENSAO_EMBEDDING,
    MODELO_EMBEDDING,
    RAIZ_PROJETO,
)
from core.logging_config import configurar_logging
from indexacao.consulta_expansao import detectar_campus_na_consulta, expandir_consulta
from indexacao.embedder import gerar_embedding_consulta
from indexacao.repositorio_duckdb import RepositorioOuroDuckDB

logger = logging.getLogger(__name__)


def executar() -> None:
    """Avalia Hit@3, Hit@5 e MRR da busca híbrida sobre o Golden Dataset."""
    configurar_logging()
    caminho_dataset = RAIZ_PROJETO / "tests" / "evals" / "golden_dataset.json"
    casos = json.loads(caminho_dataset.read_text(encoding="utf-8"))

    inicio = time.perf_counter()
    acertos_top3 = 0
    acertos_top5 = 0
    soma_rr = 0.0
    falhas: list[tuple[str, str, list[str]]] = []

    with RepositorioOuroDuckDB(CAMINHO_BANCO_OURO, dimensao=DIMENSAO_EMBEDDING, read_only=True) as repo:
        for caso in casos:
            pergunta = caso["pergunta"]
            esperada = caso["url_esperada"]
            consulta_expandida = expandir_consulta(pergunta)
            campus = detectar_campus_na_consulta(pergunta)
            emb = gerar_embedding_consulta(consulta_expandida, MODELO_EMBEDDING)
            resultados = repo.buscar_hibrido(consulta_expandida, emb, top_k=5, campus=campus)
            urls = [r.url_fonte for r in resultados]

            rank = next((i + 1 for i, u in enumerate(urls) if esperada in u), None)
            if rank is not None:
                soma_rr += 1.0 / rank
                if rank <= 3:
                    acertos_top3 += 1
                if rank <= 5:
                    acertos_top5 += 1
            else:
                falhas.append((pergunta, esperada, urls[:3]))

    total = len(casos)
    logger.info(
        "[eval] %d perguntas | Hit@3=%.1f%% (%d/%d) | Hit@5=%.1f%% (%d/%d) | MRR=%.3f | %.2fs",
        total,
        100.0 * acertos_top3 / total,
        acertos_top3,
        total,
        100.0 * acertos_top5 / total,
        acertos_top5,
        total,
        soma_rr / total,
        time.perf_counter() - inicio,
    )
    for pergunta, esperada, obtidas in falhas:
        logger.warning("[eval:miss] '%s' | esperada=%s | top3=%s", pergunta, esperada, obtidas)


if __name__ == "__main__":
    executar()
