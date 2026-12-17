from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from functools import lru_cache
import math

from fastembed.rerank.cross_encoder import TextCrossEncoder

from core.config import MODELO_RERANKER
from indexacao.repositorio_duckdb import ResultadoBuscaOuro

PontuadorCrossEncoder = Callable[[str, Sequence[str]], list[float]]


@lru_cache(maxsize=1)
def _obter_reranker(modelo_nome: str) -> TextCrossEncoder:
    """Carrega e mantém em cache o Cross-Encoder ONNX para reranking em CPU."""
    return TextCrossEncoder(model_name=modelo_nome)


def _sigmoide(valor: float) -> float:
    if valor >= 0:
        return 1.0 / (1.0 + math.exp(-min(valor, 60.0)))
    exp_v = math.exp(max(valor, -60.0))
    return exp_v / (1.0 + exp_v)


def reordenar_por_reranker(
    consulta: str,
    candidatos: list[ResultadoBuscaOuro],
    top_k: int = 5,
    modelo_nome: str = MODELO_RERANKER,
    pontuador: PontuadorCrossEncoder | None = None,
    peso_reranker: float = 0.55,
) -> list[ResultadoBuscaOuro]:
    """Reordena candidatos combinando Cross-Encoder (semântico direto) e score RRF original."""
    if not candidatos:
        return []
    if len(candidatos) == 1:
        return candidatos[:top_k]

    documentos = [f"{c.titulo} — {c.secao}\n{c.texto[:450]}" for c in candidatos]
    if pontuador is not None:
        scores_ce = list(pontuador(consulta, documentos))
    else:
        modelo = _obter_reranker(modelo_nome)
        scores_ce = [float(s) for s in modelo.rerank(consulta, documentos)]

    max_rrf = max((c.score for c in candidatos), default=1.0) or 1.0
    reordenados: list[ResultadoBuscaOuro] = []
    for cand, ce_raw in zip(candidatos, scores_ce, strict=False):
        ce_norm = _sigmoide(float(ce_raw))
        rrf_norm = max(0.0, cand.score / max_rrf)
        score_combinado = peso_reranker * ce_norm + (1.0 - peso_reranker) * rrf_norm
        reordenados.append(replace(cand, score=score_combinado))

    reordenados.sort(key=lambda r: r.score, reverse=True)
    return reordenados[:top_k]
