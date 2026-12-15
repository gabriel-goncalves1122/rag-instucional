from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Self

import duckdb

from prg_rag.modelos import ChunkPrata


@dataclass(frozen=True)
class ResultadoBuscaOuro:
    """Resultado de busca híbrida na Camada Ouro."""

    chunk_id: str
    contexto: str
    slug: str
    tipo_conteudo: str
    titulo: str
    secao: str
    texto: str
    url_fonte: str
    score: float


class RepositorioOuroDuckDB:
    """Repositório vetorial + FTS (BM25) em DuckDB para serving da Camada Ouro."""

    def __init__(self, caminho_banco: Path, dimensao: int = 384, read_only: bool = False) -> None:
        self._caminho_banco = caminho_banco
        self._dimensao = dimensao
        self._read_only = read_only
        self._conn: duckdb.DuckDBPyConnection | None = None

    def __enter__(self) -> Self:
        if not self._read_only:
            self._caminho_banco.parent.mkdir(parents=True, exist_ok=True)
        self._conn = duckdb.connect(str(self._caminho_banco), read_only=self._read_only)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    @property
    def conn(self) -> duckdb.DuckDBPyConnection:
        if self._conn is None:
            raise RuntimeError("RepositorioOuroDuckDB deve ser usado via Context Manager ('with').")
        return self._conn

    def inicializar_e_popular(self, chunks: list[ChunkPrata], embeddings: list[list[float]]) -> None:
        """Recria a tabela chunks_ouro, insere os registros e constrói o índice FTS."""
        self.conn.execute("DROP TABLE IF EXISTS chunks_ouro")
        self.conn.execute(
            f"""
            CREATE TABLE chunks_ouro (
                chunk_id VARCHAR PRIMARY KEY,
                contexto VARCHAR NOT NULL,
                slug VARCHAR NOT NULL,
                tipo_conteudo VARCHAR NOT NULL,
                titulo VARCHAR NOT NULL,
                secao VARCHAR NOT NULL,
                texto VARCHAR NOT NULL,
                url_fonte VARCHAR NOT NULL,
                hash_conteudo VARCHAR NOT NULL,
                embedding FLOAT[{self._dimensao}] NOT NULL
            )
            """
        )
        registros = [
            (
                c.chunk_id,
                c.contexto,
                c.slug,
                c.tipo_conteudo,
                c.titulo,
                c.secao,
                c.texto,
                str(c.url_fonte),
                c.hash_conteudo,
                emb,
            )
            for c, emb in zip(chunks, embeddings, strict=True)
        ]
        self.conn.executemany(
            """
            INSERT INTO chunks_ouro (
                chunk_id, contexto, slug, tipo_conteudo, titulo, secao, texto, url_fonte, hash_conteudo, embedding
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            registros,
        )
        self.conn.execute("INSTALL fts; LOAD fts;")
        self.conn.execute(
            "PRAGMA create_fts_index('chunks_ouro', 'chunk_id', 'titulo', 'secao', 'texto', overwrite=1)"
        )

    def buscar_hibrido(
        self,
        consulta: str,
        embedding_consulta: list[float],
        top_k: int = 5,
        contexto: str | None = None,
    ) -> list[ResultadoBuscaOuro]:
        """Executa busca híbrida (Vetorial + BM25 via RRF) com filtro opcional de contexto."""
        self.conn.execute("LOAD fts;")
        filtro_sql = "WHERE contexto = ?" if contexto else ""
        params_vet: list[object] = [embedding_consulta]
        params_fts: list[object] = [consulta]
        if contexto:
            params_vet.append(contexto)
            params_fts.append(contexto)

        sql = f"""
        WITH vetorial AS (
            SELECT
                chunk_id,
                ROW_NUMBER() OVER (ORDER BY array_cosine_similarity(embedding, ?::FLOAT[{self._dimensao}]) DESC) AS rank_vet
            FROM chunks_ouro
            {filtro_sql}
            LIMIT 30
        ),
        textual AS (
            SELECT
                chunk_id,
                ROW_NUMBER() OVER (ORDER BY score DESC) AS rank_fts
            FROM (
                SELECT chunk_id, contexto, fts_main_chunks_ouro.match_bm25(chunk_id, ?) AS score
                FROM chunks_ouro
            )
            WHERE score IS NOT NULL {"AND contexto = ?" if contexto else ""}
            LIMIT 30
        ),
        rrf AS (
            SELECT
                COALESCE(v.chunk_id, t.chunk_id) AS chunk_id,
                COALESCE(1.0 / (60.0 + v.rank_vet), 0.0) + COALESCE(1.0 / (60.0 + t.rank_fts), 0.0) AS rrf_score
            FROM vetorial v
            FULL OUTER JOIN textual t ON v.chunk_id = t.chunk_id
        )
        SELECT
            c.chunk_id, c.contexto, c.slug, c.tipo_conteudo, c.titulo, c.secao, c.texto, c.url_fonte, r.rrf_score
        FROM rrf r
        JOIN chunks_ouro c ON c.chunk_id = r.chunk_id
        ORDER BY r.rrf_score DESC
        LIMIT ?
        """
        rows = self.conn.execute(sql, [*params_vet, *params_fts, top_k]).fetchall()
        return [
            ResultadoBuscaOuro(
                chunk_id=row[0],
                contexto=row[1],
                slug=row[2],
                tipo_conteudo=row[3],
                titulo=row[4],
                secao=row[5],
                texto=row[6],
                url_fonte=row[7],
                score=float(row[8]),
            )
            for row in rows
        ]
