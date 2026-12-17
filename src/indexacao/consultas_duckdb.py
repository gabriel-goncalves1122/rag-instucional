from __future__ import annotations

import json
import re

import duckdb

from core.modelos import CursoEstruturado
from indexacao.construtor_esquema_duckdb import tabela_existe
from indexacao.modelos_ouro import (
    NotaCorteConsulta,
    ResultadoBuscaOuro,
    chave_curso_canonica,
    normalizar_sem_acento,
)

_STOPWORDS_TITULO = frozenset(
    {
        "como",
        "para",
        "qual",
        "quais",
        "onde",
        "sobre",
        "unifei",
        "posso",
        "fazer",
        "funciona",
        "existe",
        "curso",
        "cursos",
        "aluno",
        "alunos",
    }
)


def _extrair_termos_titulo(consulta: str) -> list[str]:
    norm = normalizar_sem_acento(consulta)
    tokens = re.findall(r"[a-z0-9]{4,}", norm)
    unicos: list[str] = []
    for tok in tokens:
        if tok not in _STOPWORDS_TITULO and tok not in unicos:
            unicos.append(tok)
    return unicos[:5]


def _row_para_curso(r: tuple[object, ...]) -> CursoEstruturado:
    return CursoEstruturado(
        slug=str(r[0]),
        nome=str(r[1]),
        campus=str(r[2]),
        unidade_academica=str(r[3] or ""),
        coordenador=str(r[4]),
        duracao=str(r[5]),
        turno=str(r[6]),
        email=str(r[7]),
        url_curso=str(r[8]),
        url_ppc_sigaa=str(r[9]),
        url_emec=str(r[10]),
    )


def executar_busca_hibrida(
    conn: duckdb.DuckDBPyConnection,
    consulta: str,
    embedding_consulta: list[float],
    dimensao: int,
    top_k: int = 5,
    contexto: str | None = None,
    campus: str | None = None,
    *,
    diversificar_por_doc: bool = True,
) -> list[ResultadoBuscaOuro]:
    """Executa busca hÃ­brida (Vetorial + BM25 via RRF) com bÃ´nus de tÃ­tulo, vigÃªncia e diversidade por documento."""
    conn.execute("LOAD fts;")

    condicoes: list[str] = []
    params_filtro: list[object] = []
    if contexto:
        condicoes.append("d.contexto = ?")
        params_filtro.append(contexto)
    if campus:
        condicoes.append("(f.campus_id = ? OR f.campus_id = 'geral')")
        params_filtro.append(campus)

    where_sql = f"WHERE {' AND '.join(condicoes)}" if condicoes else ""
    and_sql = f"AND {' AND '.join(condicoes)}" if condicoes else ""

    termos_titulo = _extrair_termos_titulo(consulta)
    if termos_titulo:
        parcelas_titulo = [
            "CASE WHEN strip_accents(lower(d.titulo || ' ' || d.slug)) LIKE ? THEN 1 ELSE 0 END"
            for _ in termos_titulo
        ]
        params_titulo: list[object] = [f"%{t}%" for t in termos_titulo]
        expr_titulo = f"LEAST(1.42, 1.0 + 0.14 * ({' + '.join(parcelas_titulo)}))"
    else:
        params_titulo = []
        expr_titulo = "1.0"

    tokens_consulta = set(re.findall(r"[a-z0-9]+", normalizar_sem_acento(consulta)))
    eh_busca_curso = not contexto and bool(
        tokens_consulta & {"curso", "duracao", "coordenacao", "turno", "semestres"}
    )
    expr_curso = (
        "CASE WHEN d.contexto = 'cursos_individuais' THEN 1.20 ELSE 1.0 END"
        if eh_busca_curso
        else "1.0"
    )

    qualify_sql = (
        "QUALIFY ROW_NUMBER() OVER (PARTITION BY f.doc_id ORDER BY score_final DESC) = 1"
        if diversificar_por_doc and top_k >= 2
        else ""
    )

    sql = f"""
    WITH vetorial AS (
        SELECT
            f.chunk_id,
            ROW_NUMBER() OVER (ORDER BY array_cosine_similarity(f.embedding, ?::FLOAT[{dimensao}]) DESC) AS rank_vet
        FROM fato_chunks_rag f
        JOIN dim_documentos d ON d.doc_id = f.doc_id
        {where_sql}
        LIMIT 40
    ),
    textual AS (
        SELECT
            chunk_id,
            ROW_NUMBER() OVER (ORDER BY score DESC) AS rank_fts
        FROM (
            SELECT
                f.chunk_id,
                fts_main_fato_chunks_rag.match_bm25(f.chunk_id, ?) AS score
            FROM fato_chunks_rag f
            JOIN dim_documentos d ON d.doc_id = f.doc_id
            {where_sql}
        )
        WHERE score IS NOT NULL
        LIMIT 40
    ),
    rrf AS (
        SELECT
            COALESCE(v.chunk_id, t.chunk_id) AS chunk_id,
            COALESCE(1.0 / (60.0 + v.rank_vet), 0.0) + COALESCE(1.0 / (60.0 + t.rank_fts), 0.0) AS rrf_score
        FROM vetorial v
        FULL OUTER JOIN textual t ON v.chunk_id = t.chunk_id
    )
    SELECT
        f.chunk_id, d.contexto, d.slug, d.tipo_conteudo, d.titulo, f.secao,
        f.campus_id, f.texto, d.url_fonte,
        (
            r.rrf_score
            * d.prioridade_fonte
            * CASE
                WHEN d.ano_vigencia >= 2026 THEN 1.12
                WHEN d.ano_vigencia = 2025 THEN 1.05
                ELSE 1.0
              END
            * ({expr_titulo})
            * ({expr_curso})
        ) AS score_final,
        d.links_referenciados, d.ano_vigencia
    FROM rrf r
    JOIN fato_chunks_rag f ON f.chunk_id = r.chunk_id
    JOIN dim_documentos d ON d.doc_id = f.doc_id
    WHERE 1=1 {and_sql}
    {qualify_sql}
    ORDER BY score_final DESC
    LIMIT ?
    """
    params = [
        embedding_consulta,
        *params_filtro,
        consulta,
        *params_filtro,
        *params_titulo,
        *params_filtro,
        top_k,
    ]
    rows = conn.execute(sql, params).fetchall()

    return [
        ResultadoBuscaOuro(
            chunk_id=row[0],
            contexto=row[1],
            slug=row[2],
            tipo_conteudo=row[3],
            titulo=row[4],
            secao=row[5],
            campus=row[6],
            texto=row[7],
            url_fonte=row[8],
            score=float(row[9]),
            links_referenciados=tuple(json.loads(row[10])) if row[10] else (),
            ano_vigencia=row[11],
        )
        for row in rows
    ]



from indexacao.consultas_estruturadas_duckdb import (  # noqa: E402, F401
    consultar_cursos_estruturados,
    consultar_cursos_por_texto,
    consultar_documentos_por_tema,
    consultar_ranking_notas_corte,
    executar_consulta_notas_corte,
    listar_cursos_por_filtro,
)
