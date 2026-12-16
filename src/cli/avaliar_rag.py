from collections import defaultdict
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
from ia.mcp_servidor import _buscar_trechos_diversos
from indexacao.consulta_expansao import detectar_campus_na_consulta, expandir_consulta
from indexacao.embedder import gerar_embedding_consulta
from indexacao.repositorio_duckdb import RepositorioOuroDuckDB

logger = logging.getLogger(__name__)

_CASOS_CONSTELACAO_SQL: tuple[tuple[str, str, str], ...] = (
    (
        "Qual foi a nota de corte de Ciência da Computação no SISU 2026 em Itajubá?",
        "fato_notas_corte",
        "782.33",
    ),
    (
        "Quais cursos existem no campus de Pouso Alegre?",
        "lista_cursos",
        "Engenharia de Software",
    ),
    (
        "Quais são os cursos mais concorridos da UNIFEI em 2026?",
        "fato_notas_corte",
        "cand/vaga",
    ),
    (
        "Qual foi a nota de corte de Física Bacharelado em 2024 na cota LB_EP?",
        "fato_notas_corte",
        "LB_EP=",
    ),
)


def _avaliar_retrieval_hibrido(casos: list[dict[str, object]]) -> None:
    inicio = time.perf_counter()
    acertos_top1 = 0
    acertos_top3 = 0
    acertos_top5 = 0
    soma_rr = 0.0
    por_categoria: dict[str, dict[str, float]] = defaultdict(
        lambda: {"total": 0, "top1": 0, "top3": 0, "top5": 0, "rr": 0.0}
    )
    falhas: list[tuple[str, str, list[str], list[str]]] = []

    with RepositorioOuroDuckDB(CAMINHO_BANCO_OURO, dimensao=DIMENSAO_EMBEDDING, read_only=True) as repo:
        for caso in casos:
            pergunta = str(caso["pergunta"])
            categoria = str(caso.get("categoria", "geral"))
            urls_aceitas = [str(u) for u in (caso.get("urls_aceitas") or [caso["url_esperada"]])]

            consulta_expandida = expandir_consulta(pergunta)
            campus = detectar_campus_na_consulta(pergunta)
            emb = gerar_embedding_consulta(consulta_expandida, MODELO_EMBEDDING)
            resultados = repo.buscar_hibrido(consulta_expandida, emb, top_k=5, campus=campus)
            urls = [r.url_fonte for r in resultados]

            rank = next((i + 1 for i, u in enumerate(urls) if any(esp in u for esp in urls_aceitas)), None)
            stats = por_categoria[categoria]
            stats["total"] += 1

            if rank is not None:
                rr = 1.0 / rank
                soma_rr += rr
                stats["rr"] += rr
                if rank == 1:
                    acertos_top1 += 1
                    stats["top1"] += 1
                if rank <= 3:
                    acertos_top3 += 1
                    stats["top3"] += 1
                if rank <= 5:
                    acertos_top5 += 1
                    stats["top5"] += 1
            else:
                falhas.append((categoria, pergunta, urls_aceitas, urls[:3]))

    total = len(casos)
    logger.info(
        "[eval:rag] %d perguntas | Hit@1=%.1f%% (%d/%d) | Hit@3=%.1f%% (%d/%d) | Hit@5=%.1f%% (%d/%d) | MRR=%.3f | %.2fs",
        total,
        100.0 * acertos_top1 / total,
        acertos_top1,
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
    for cat, st in sorted(por_categoria.items()):
        n = int(st["total"])
        logger.info(
            "  [eval:%-13s] n=%2d | Hit@1=%5.1f%% | Hit@3=%5.1f%% | Hit@5=%5.1f%% | MRR=%.3f",
            cat,
            n,
            100.0 * st["top1"] / n,
            100.0 * st["top3"] / n,
            100.0 * st["top5"] / n,
            st["rr"] / n,
        )
    for cat, pergunta, esperadas, obtidas in falhas:
        logger.warning("[eval:miss:%s] '%s' | esperada=%s | top3=%s", cat, pergunta, esperadas, obtidas)


def _avaliar_roteamento_sql_constelacao() -> None:
    acertos = 0
    for pergunta, tipo_esperado, texto_esperado in _CASOS_CONSTELACAO_SQL:
        trechos = _buscar_trechos_diversos(pergunta)
        encontrou = any(
            t.tipo_conteudo == tipo_esperado and texto_esperado in t.texto
            for t in trechos
        )
        if encontrou:
            acertos += 1
        else:
            logger.warning(
                "[eval:sql:miss] '%s' | esperado=(%s, %s) | obtidos=%s",
                pergunta,
                tipo_esperado,
                texto_esperado,
                [(t.tipo_conteudo, t.texto[:80]) for t in trechos],
            )
    total = len(_CASOS_CONSTELACAO_SQL)
    logger.info("[eval:sql] Constelação & Roteamento MCP: %d/%d (%.1f%%)", acertos, total, 100.0 * acertos / total)


def executar() -> None:
    """Executa avaliação estratificada de Retrieval Híbrido (Hit@1/3/5, MRR) e Roteamento SQL."""
    configurar_logging()
    caminho_dataset = RAIZ_PROJETO / "tests" / "evals" / "golden_dataset.json"
    casos = json.loads(caminho_dataset.read_text(encoding="utf-8"))
    _avaliar_retrieval_hibrido(casos)
    _avaliar_roteamento_sql_constelacao()


if __name__ == "__main__":
    executar()
