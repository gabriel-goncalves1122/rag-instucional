from __future__ import annotations

import json
import duckdb

from core.modelos import CursoEstruturado
from indexacao.construtor_esquema_duckdb import tabela_existe
from indexacao.modelos_ouro import (
    NotaCorteConsulta,
    ResultadoBuscaOuro,
    chave_curso_canonica,
    normalizar_sem_acento,
)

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


def consultar_cursos_estruturados(
    conn: duckdb.DuckDBPyConnection,
    nome_ou_termo: str,
    campus: str | None = None,
) -> list[CursoEstruturado]:
    """Consulta cursos estruturados em dim_cursos + dim_unidades_academicas."""
    if not tabela_existe(conn, "dim_cursos"):
        return []
    termo = f"%{chave_curso_canonica(nome_ou_termo)}%"
    sql = """
    SELECT c.slug, c.nome, c.campus_id, COALESCE(u.nome, ''), c.coordenador,
           c.duracao, c.turno, c.email, c.url_curso, c.url_ppc_sigaa, c.url_emec
    FROM dim_cursos c
    LEFT JOIN dim_unidades_academicas u ON u.unidade_id = c.unidade_id
    WHERE c.nome_normalizado LIKE ?
      AND c.slug NOT LIKE 'cops-%'
    """
    params: list[object] = [termo]
    if campus:
        sql += " AND lower(c.campus_id) = ?"
        params.append(campus.strip().lower())
    sql += " ORDER BY c.nome, c.campus_id"
    return [_row_para_curso(r) for r in conn.execute(sql, params).fetchall()]


def listar_cursos_por_filtro(
    conn: duckdb.DuckDBPyConnection,
    *,
    campus: str | None = None,
    area_ou_unidade: str | None = None,
    turno: str | None = None,
) -> list[CursoEstruturado]:
    """Lista cursos de graduaÃ§Ã£o filtrados por campus, Ã¡rea/unidade acadÃªmica ou turno."""
    if not tabela_existe(conn, "dim_cursos"):
        return []
    sql = """
    SELECT c.slug, c.nome, c.campus_id, COALESCE(u.nome, ''), c.coordenador,
           c.duracao, c.turno, c.email, c.url_curso, c.url_ppc_sigaa, c.url_emec
    FROM dim_cursos c
    LEFT JOIN dim_unidades_academicas u ON u.unidade_id = c.unidade_id
    WHERE c.slug NOT LIKE 'cops-%'
    """
    params: list[object] = []
    if campus:
        sql += " AND lower(c.campus_id) = ?"
        params.append(campus.strip().lower())
    if area_ou_unidade:
        area_canon = chave_curso_canonica(area_ou_unidade)
        if area_canon == "computacao":
            padrao_area = r"(computacao|software|sistemas de informacao|inteligencia artificial|ciberseguranca)"
            sql += " AND regexp_matches(c.nome_normalizado, ?)"
            params.append(padrao_area)
        else:
            termo = f"%{area_canon}%"
            sql += " AND (c.nome_normalizado LIKE ? OR lower(COALESCE(u.sigla, '')) LIKE ? OR lower(COALESCE(u.nome, '')) LIKE ?)"
            params.extend([termo, f"%{area_ou_unidade.strip().lower()}%", f"%{area_ou_unidade.strip().lower()}%"])
    if turno:
        sql += " AND lower(c.turno) LIKE ?"
        params.append(f"%{turno.strip().lower()}%")
    sql += """
    ORDER BY
        CASE c.campus_id
            WHEN 'itajuba' THEN 1
            WHEN 'itabira' THEN 2
            WHEN 'pouso_alegre' THEN 3
            WHEN 'ead' THEN 4
            WHEN 'semipresencial' THEN 5
            ELSE 6
        END,
        c.nome
    """
    return [_row_para_curso(r) for r in conn.execute(sql, params).fetchall()]


def consultar_cursos_por_texto(
    conn: duckdb.DuckDBPyConnection,
    consulta: str,
    campus: str | None = None,
    *,
    incluir_cops: bool = False,
) -> list[CursoEstruturado]:
    """Encontra cursos cujo nome aparece na consulta do usuÃ¡rio."""
    if not tabela_existe(conn, "dim_cursos"):
        return []
    norm_consulta = chave_curso_canonica(consulta)
    sql = """
    SELECT c.slug, c.nome, c.campus_id, COALESCE(u.nome, ''), c.coordenador,
           c.duracao, c.turno, c.email, c.url_curso, c.url_ppc_sigaa, c.url_emec,
           c.nome_normalizado
    FROM dim_cursos c
    LEFT JOIN dim_unidades_academicas u ON u.unidade_id = c.unidade_id
    WHERE 1=1
    """
    params: list[object] = []
    if not incluir_cops:
        sql += " AND c.slug NOT LIKE 'cops-%'"
    if campus:
        sql += " AND lower(c.campus_id) = ?"
        params.append(campus.strip().lower())

    encontrados: list[CursoEstruturado] = []
    vistos: set[tuple[str, str]] = set()
    for r in conn.execute(sql, params).fetchall():
        chave_norm = str(r[11])
        if chave_norm and chave_norm in norm_consulta and (chave_norm, str(r[2])) not in vistos:
            vistos.add((chave_norm, str(r[2])))
            encontrados.append(_row_para_curso(r))
    return encontrados[:3]


def _rows_para_notas_corte(rows: list[tuple[object, ...]]) -> list[NotaCorteConsulta]:
    return [
        NotaCorteConsulta(
            ano=int(r[0]),
            processo=str(r[1]),
            campus=str(r[2]),
            curso=str(r[3]),
            modalidade=str(r[4]),
            descricao_modalidade=str(r[5]),
            vagas=int(r[6]) if r[6] is not None else None,
            candidatos=int(r[7]) if r[7] is not None else None,
            relacao_cand_vaga=float(r[8]) if r[8] is not None else None,
            nota_corte=float(r[9]),
        )
        for r in rows
    ]


def executar_consulta_notas_corte(
    conn: duckdb.DuckDBPyConnection,
    curso: str,
    *,
    ano: int | None = None,
    processo: str | None = None,
    modalidade: str | None = None,
    campus: str | None = None,
    limite: int = 30,
) -> list[NotaCorteConsulta]:
    """Consulta mÃ©tricas exatas de notas de corte e concorrÃªncia na ConstelaÃ§Ã£o."""
    if not tabela_existe(conn, "fato_notas_corte"):
        return []

    termo = f"%{chave_curso_canonica(curso)}%"
    condicoes = ["c.nome_normalizado LIKE ?"]
    params: list[object] = [termo]

    if ano is not None:
        condicoes.append("f.ano = ?")
        params.append(ano)
    if processo:
        condicoes.append("lower(f.processo_id) = ?")
        params.append(processo.strip().lower())
    if modalidade:
        condicoes.append("upper(f.modalidade_id) = ?")
        params.append(modalidade.strip().upper())
    if campus:
        condicoes.append("lower(f.campus_id) = ?")
        params.append(campus.strip().lower())

    sql = f"""
    SELECT
        f.ano, f.processo_id, f.campus_id, c.nome,
        f.modalidade_id, m.descricao, f.vagas, f.candidatos,
        f.relacao_cand_vaga, f.nota_corte
    FROM fato_notas_corte f
    JOIN dim_cursos c ON c.curso_id = f.curso_id
    JOIN dim_modalidades_cota m ON m.modalidade_id = f.modalidade_id
    WHERE {' AND '.join(condicoes)}
    ORDER BY f.ano DESC, c.nome, f.campus_id,
             CASE WHEN f.modalidade_id = 'AC' THEN 0 ELSE 1 END,
             f.modalidade_id
    LIMIT ?
    """
    params.append(limite)
    return _rows_para_notas_corte(conn.execute(sql, params).fetchall())


def consultar_ranking_notas_corte(
    conn: duckdb.DuckDBPyConnection,
    *,
    ano: int | None = None,
    campus: str | None = None,
    modalidade: str = "AC",
    ordenar_por: str = "nota_corte",
    ordem_desc: bool = True,
    nota_maxima: float | None = None,
    limite: int = 10,
) -> list[NotaCorteConsulta]:
    """Consulta comparativa (ranking de maior/menor nota de corte ou concorrÃªncia) na ConstelaÃ§Ã£o."""
    if not tabela_existe(conn, "fato_notas_corte"):
        return []

    ano_alvo = ano or conn.execute("SELECT MAX(ano) FROM fato_notas_corte").fetchone()[0]
    if ano_alvo is None:
        return []

    condicoes = ["f.ano = ?", "upper(f.modalidade_id) = ?"]
    params: list[object] = [int(ano_alvo), modalidade.strip().upper()]

    if campus:
        condicoes.append("lower(f.campus_id) = ?")
        params.append(campus.strip().lower())
    if nota_maxima is not None:
        condicoes.append("f.nota_corte <= ?")
        params.append(float(nota_maxima))

    coluna_ordem = "f.relacao_cand_vaga" if ordenar_por == "concorrencia" else "f.nota_corte"
    direcao = "DESC" if ordem_desc else "ASC"

    sql = f"""
    SELECT
        f.ano, f.processo_id, f.campus_id, c.nome,
        f.modalidade_id, m.descricao, f.vagas, f.candidatos,
        f.relacao_cand_vaga, f.nota_corte
    FROM fato_notas_corte f
    JOIN dim_cursos c ON c.curso_id = f.curso_id
    JOIN dim_modalidades_cota m ON m.modalidade_id = f.modalidade_id
    WHERE {' AND '.join(condicoes)} AND {coluna_ordem} IS NOT NULL
    ORDER BY {coluna_ordem} {direcao}, c.nome
    LIMIT ?
    """
    params.append(limite)
    return _rows_para_notas_corte(conn.execute(sql, params).fetchall())


def consultar_documentos_por_tema(
    conn: duckdb.DuckDBPyConnection,
    termo: str,
    *,
    contexto: str | None = None,
    ano: int | None = None,
    limite: int = 8,
) -> list[dict[str, object]]:
    """Lista documentos oficiais e links referenciados em dim_documentos por tema/ano."""
    if not tabela_existe(conn, "dim_documentos"):
        return []

    condicoes = ["lower(titulo || ' ' || slug) LIKE ?"]
    params: list[object] = [f"%{termo.strip().lower()}%"]
    if contexto:
        condicoes.append("contexto = ?")
        params.append(contexto)
    if ano is not None:
        condicoes.append("ano_vigencia = ?")
        params.append(ano)

    sql = f"""
    SELECT doc_id, contexto, titulo, url_fonte, ano_vigencia, links_referenciados
    FROM dim_documentos
    WHERE {' AND '.join(condicoes)}
    ORDER BY COALESCE(ano_vigencia, 0) DESC, prioridade_fonte DESC, titulo
    LIMIT ?
    """
    params.append(limite)
    rows = conn.execute(sql, params).fetchall()
    return [
        {
            "doc_id": r[0],
            "contexto": r[1],
            "titulo": r[2],
            "url_fonte": r[3],
            "ano_vigencia": r[4],
            "links_referenciados": json.loads(r[5]) if r[5] else [],
        }
        for r in rows
    ]
