from __future__ import annotations

import json
import re

import duckdb

from core.modelos import ChunkPrata, CursoEstruturado, RegistroNotaCorte
from indexacao.modelos_ouro import (
    DESCRICOES_MODALIDADES,
    NOMES_CAMPUS,
    NOMES_PROCESSOS,
    chave_curso_canonica,
    extrair_sigla_unidade,
)


def tabela_existe(conn: duckdb.DuckDBPyConnection, nome: str) -> bool:
    """Verifica se uma tabela existe no schema atual do DuckDB."""
    qtd = conn.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = ?",
        [nome],
    ).fetchone()[0]
    return bool(qtd)


def garantir_dim_campus(
    conn: duckdb.DuckDBPyConnection,
    codigos_extras: set[str] | None = None,
) -> None:
    """Cria e popula a dimensão compartilhada dim_campus."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS dim_campus (
            campus_id VARCHAR PRIMARY KEY,
            nome VARCHAR NOT NULL,
            cidade VARCHAR NOT NULL
        )
        """
    )
    todos = dict(NOMES_CAMPUS)
    for cod in codigos_extras or set():
        if cod and cod not in todos:
            todos[cod] = (cod.replace("_", " ").title(), cod.replace("_", " ").title())
    conn.executemany(
        "INSERT OR IGNORE INTO dim_campus (campus_id, nome, cidade) VALUES (?, ?, ?)",
        [(cid, nome, cidade) for cid, (nome, cidade) in todos.items()],
    )


def criar_views_analiticas(conn: duckdb.DuckDBPyConnection) -> None:
    """Cria views desnormalizadas de conveniência sobre o esquema Constelação."""
    if tabela_existe(conn, "fato_chunks_rag") and tabela_existe(conn, "dim_documentos"):
        conn.execute(
            """
            CREATE OR REPLACE VIEW vw_chunks_ouro AS
            SELECT
                f.chunk_id, d.contexto, d.slug, d.tipo_conteudo, d.titulo,
                f.secao, f.campus_id AS campus, d.prioridade_fonte,
                f.texto, d.url_fonte, d.ano_vigencia, d.links_referenciados
            FROM fato_chunks_rag f
            JOIN dim_documentos d ON d.doc_id = f.doc_id
            """
        )
    if tabela_existe(conn, "dim_cursos") and tabela_existe(conn, "dim_unidades_academicas"):
        conn.execute(
            """
            CREATE OR REPLACE VIEW vw_cursos_ouro AS
            SELECT
                c.curso_id, c.slug, c.nome, c.campus_id AS campus,
                u.sigla AS unidade_sigla, u.nome AS unidade_academica,
                c.coordenador, c.duracao, c.turno, c.email,
                c.url_curso, c.url_ppc_sigaa, c.url_emec
            FROM dim_cursos c
            LEFT JOIN dim_unidades_academicas u ON u.unidade_id = c.unidade_id
            """
        )


def popular_chunks_rag(
    conn: duckdb.DuckDBPyConnection,
    chunks: list[ChunkPrata],
    embeddings: list[list[float]],
    dimensao: int,
) -> None:
    """Cria e popula dim_documentos, fato_chunks_rag e o índice FTS (BM25)."""
    garantir_dim_campus(conn, {c.campus or "geral" for c in chunks})

    conn.execute("DROP VIEW IF EXISTS vw_chunks_ouro")
    conn.execute("DROP TABLE IF EXISTS fato_chunks_rag")
    conn.execute("DROP TABLE IF EXISTS dim_documentos")

    conn.execute(
        """
        CREATE TABLE dim_documentos (
            doc_id VARCHAR PRIMARY KEY,
            contexto VARCHAR NOT NULL,
            slug VARCHAR NOT NULL,
            tipo_conteudo VARCHAR NOT NULL,
            titulo VARCHAR NOT NULL,
            url_fonte VARCHAR NOT NULL,
            prioridade_fonte DOUBLE NOT NULL,
            ano_vigencia INTEGER,
            links_referenciados VARCHAR NOT NULL
        )
        """
    )
    conn.execute(
        f"""
        CREATE TABLE fato_chunks_rag (
            chunk_id VARCHAR PRIMARY KEY,
            doc_id VARCHAR NOT NULL REFERENCES dim_documentos(doc_id),
            campus_id VARCHAR NOT NULL REFERENCES dim_campus(campus_id),
            secao VARCHAR NOT NULL,
            texto VARCHAR NOT NULL,
            hash_conteudo VARCHAR NOT NULL,
            embedding FLOAT[{dimensao}] NOT NULL
        )
        """
    )

    docs_por_id: dict[str, tuple[object, ...]] = {}
    links_por_doc: dict[str, list[str]] = {}
    fatos_registros: list[tuple[object, ...]] = []

    for c, emb in zip(chunks, embeddings, strict=True):
        doc_id = f"{c.contexto}__{c.slug}__{c.tipo_conteudo}"
        atuais = links_por_doc.setdefault(doc_id, [])
        for link in c.links_referenciados:
            if link not in atuais:
                atuais.append(link)

        if doc_id not in docs_por_id:
            docs_por_id[doc_id] = (
                doc_id,
                c.contexto,
                c.slug,
                c.tipo_conteudo,
                c.titulo,
                str(c.url_fonte),
                c.prioridade_fonte,
                c.ano_vigencia,
            )

        fatos_registros.append(
            (c.chunk_id, doc_id, c.campus or "geral", c.secao, c.texto, c.hash_conteudo, emb)
        )

    conn.executemany(
        """
        INSERT INTO dim_documentos (
            doc_id, contexto, slug, tipo_conteudo, titulo, url_fonte,
            prioridade_fonte, ano_vigencia, links_referenciados
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [(*vals, json.dumps(links_por_doc[doc_id], ensure_ascii=False)) for doc_id, vals in docs_por_id.items()],
    )
    conn.executemany(
        """
        INSERT INTO fato_chunks_rag (
            chunk_id, doc_id, campus_id, secao, texto, hash_conteudo, embedding
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        fatos_registros,
    )
    conn.execute("INSTALL fts; LOAD fts;")
    conn.execute("PRAGMA create_fts_index('fato_chunks_rag', 'chunk_id', 'secao', 'texto', overwrite=1)")
    criar_views_analiticas(conn)


def popular_cursos_snowflake(conn: duckdb.DuckDBPyConnection, cursos: list[CursoEstruturado]) -> None:
    """Cria e popula as dimensões Snowflake dim_unidades_academicas e dim_cursos."""
    garantir_dim_campus(conn, {c.campus for c in cursos})

    conn.execute("DROP VIEW IF EXISTS vw_cursos_ouro")
    conn.execute("DROP TABLE IF EXISTS fato_notas_corte")
    conn.execute("DROP TABLE IF EXISTS dim_cursos")
    conn.execute("DROP TABLE IF EXISTS dim_unidades_academicas")

    conn.execute(
        """
        CREATE TABLE dim_unidades_academicas (
            unidade_id INTEGER PRIMARY KEY,
            sigla VARCHAR NOT NULL UNIQUE,
            nome VARCHAR NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE dim_cursos (
            curso_id INTEGER PRIMARY KEY,
            slug VARCHAR NOT NULL UNIQUE,
            nome VARCHAR NOT NULL,
            nome_normalizado VARCHAR NOT NULL,
            campus_id VARCHAR NOT NULL REFERENCES dim_campus(campus_id),
            unidade_id INTEGER REFERENCES dim_unidades_academicas(unidade_id),
            coordenador VARCHAR NOT NULL,
            duracao VARCHAR NOT NULL,
            turno VARCHAR NOT NULL,
            email VARCHAR NOT NULL,
            url_curso VARCHAR NOT NULL,
            url_ppc_sigaa VARCHAR NOT NULL,
            url_emec VARCHAR NOT NULL
        )
        """
    )

    if not cursos:
        criar_views_analiticas(conn)
        return

    unidades_mapa: dict[str, tuple[int, str, str]] = {}
    registros_cursos: list[tuple[object, ...]] = []
    prox_unidade_id = 1

    for idx, c in enumerate(cursos, start=1):
        sigla, nome_unidade = extrair_sigla_unidade(c.unidade_academica)
        if sigla not in unidades_mapa:
            unidades_mapa[sigla] = (prox_unidade_id, sigla, nome_unidade)
            prox_unidade_id += 1
        registros_cursos.append(
            (
                idx,
                c.slug,
                c.nome,
                chave_curso_canonica(c.nome),
                c.campus,
                unidades_mapa[sigla][0],
                c.coordenador,
                c.duracao,
                c.turno,
                c.email,
                str(c.url_curso),
                c.url_ppc_sigaa,
                c.url_emec,
            )
        )

    conn.executemany(
        "INSERT INTO dim_unidades_academicas (unidade_id, sigla, nome) VALUES (?, ?, ?)",
        list(unidades_mapa.values()),
    )
    conn.executemany(
        """
        INSERT INTO dim_cursos (
            curso_id, slug, nome, nome_normalizado, campus_id, unidade_id,
            coordenador, duracao, turno, email, url_curso, url_ppc_sigaa, url_emec
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        registros_cursos,
    )
    criar_views_analiticas(conn)


def popular_notas_corte(conn: duckdb.DuckDBPyConnection, registros: list[RegistroNotaCorte]) -> None:
    """Popula dimensões de processo/modalidade e a tabela Fato fato_notas_corte."""
    garantir_dim_campus(conn, {r.campus for r in registros})
    if not tabela_existe(conn, "dim_cursos"):
        popular_cursos_snowflake(conn, [])

    conn.execute("DROP TABLE IF EXISTS fato_notas_corte")
    conn.execute("DROP TABLE IF EXISTS dim_processos_seletivos")
    conn.execute("DROP TABLE IF EXISTS dim_modalidades_cota")

    conn.execute("CREATE TABLE dim_processos_seletivos (processo_id VARCHAR PRIMARY KEY, nome VARCHAR NOT NULL)")
    conn.execute("CREATE TABLE dim_modalidades_cota (modalidade_id VARCHAR PRIMARY KEY, descricao VARCHAR NOT NULL)")
    conn.execute(
        """
        CREATE TABLE fato_notas_corte (
            id INTEGER PRIMARY KEY,
            curso_id INTEGER NOT NULL REFERENCES dim_cursos(curso_id),
            campus_id VARCHAR NOT NULL REFERENCES dim_campus(campus_id),
            processo_id VARCHAR NOT NULL REFERENCES dim_processos_seletivos(processo_id),
            modalidade_id VARCHAR NOT NULL REFERENCES dim_modalidades_cota(modalidade_id),
            ano INTEGER NOT NULL,
            vagas INTEGER,
            candidatos INTEGER,
            relacao_cand_vaga DOUBLE,
            nota_corte DOUBLE NOT NULL
        )
        """
    )

    processos = dict(NOMES_PROCESSOS)
    modalidades = dict(DESCRICOES_MODALIDADES)
    for r in registros:
        processos.setdefault(r.processo, r.processo.upper())
        modalidades.setdefault(r.modalidade, r.modalidade)

    conn.executemany("INSERT INTO dim_processos_seletivos VALUES (?, ?)", list(processos.items()))
    conn.executemany("INSERT INTO dim_modalidades_cota VALUES (?, ?)", list(modalidades.items()))

    cursos_existentes = conn.execute("SELECT curso_id, nome_normalizado, campus_id FROM dim_cursos").fetchall()
    mapa_cursos: dict[tuple[str, str], int] = {(n, cid): k for k, n, cid in cursos_existentes}
    prox_curso_id = max((k for k, _, _ in cursos_existentes), default=0) + 1
    novos_cursos: list[tuple[object, ...]] = []
    fatos: list[tuple[object, ...]] = []

    for idx, r in enumerate(registros, start=1):
        chave_curso = (chave_curso_canonica(r.curso), r.campus)
        curso_id = mapa_cursos.get(chave_curso)
        if curso_id is None:
            slug_curso = re.sub(r"[^a-z0-9]+", "-", chave_curso[0]).strip("-")
            curso_id = prox_curso_id
            prox_curso_id += 1
            mapa_cursos[chave_curso] = curso_id
            novos_cursos.append(
                (
                    curso_id,
                    f"cops-{r.campus}-{slug_curso}"[:70],
                    r.curso,
                    chave_curso[0],
                    r.campus,
                    None,
                    "",
                    "",
                    "",
                    "",
                    r.url_fonte or "https://prg.unifei.edu.br/cops/",
                    "",
                    "",
                )
            )
        fatos.append(
            (idx, curso_id, r.campus, r.processo, r.modalidade, r.ano, r.vagas, r.candidatos, r.relacao_cand_vaga, r.nota_corte)
        )

    if novos_cursos:
        conn.executemany(
            """
            INSERT INTO dim_cursos (
                curso_id, slug, nome, nome_normalizado, campus_id, unidade_id,
                coordenador, duracao, turno, email, url_curso, url_ppc_sigaa, url_emec
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            novos_cursos,
        )
    if fatos:
        conn.executemany(
            """
            INSERT INTO fato_notas_corte (
                id, curso_id, campus_id, processo_id, modalidade_id,
                ano, vagas, candidatos, relacao_cand_vaga, nota_corte
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            fatos,
        )
