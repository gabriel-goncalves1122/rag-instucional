from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Self
import unicodedata

import duckdb

from core.modelos import ChunkPrata, CursoEstruturado


@dataclass(frozen=True)
class ResultadoBuscaOuro:
    """Resultado de busca híbrida na Camada Ouro."""

    chunk_id: str
    contexto: str
    slug: str
    tipo_conteudo: str
    titulo: str
    secao: str
    campus: str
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
                campus VARCHAR NOT NULL,
                prioridade_fonte DOUBLE NOT NULL,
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
                c.campus,
                c.prioridade_fonte,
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
                chunk_id, contexto, slug, tipo_conteudo, titulo, secao, campus,
                prioridade_fonte, texto, url_fonte, hash_conteudo, embedding
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
        campus: str | None = None,
    ) -> list[ResultadoBuscaOuro]:
        """Executa busca híbrida (Vetorial + BM25 via RRF ponderado) com filtros opcionais."""
        self.conn.execute("LOAD fts;")

        condicoes: list[str] = []
        params_filtro: list[object] = []
        if contexto:
            condicoes.append("contexto = ?")
            params_filtro.append(contexto)
        if campus:
            condicoes.append("(campus = ? OR campus = 'geral')")
            params_filtro.append(campus)

        where_vet = f"WHERE {' AND '.join(condicoes)}" if condicoes else ""
        and_fts = f"AND {' AND '.join(condicoes)}" if condicoes else ""

        sql = f"""
        WITH vetorial AS (
            SELECT
                chunk_id,
                ROW_NUMBER() OVER (ORDER BY array_cosine_similarity(embedding, ?::FLOAT[{self._dimensao}]) DESC) AS rank_vet
            FROM chunks_ouro
            {where_vet}
            LIMIT 30
        ),
        textual AS (
            SELECT
                chunk_id,
                ROW_NUMBER() OVER (ORDER BY score DESC) AS rank_fts
            FROM (
                SELECT chunk_id, contexto, campus, fts_main_chunks_ouro.match_bm25(chunk_id, ?) AS score
                FROM chunks_ouro
            )
            WHERE score IS NOT NULL {and_fts}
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
            c.chunk_id, c.contexto, c.slug, c.tipo_conteudo, c.titulo, c.secao, c.campus,
            c.texto, c.url_fonte, (r.rrf_score * c.prioridade_fonte) AS score_final
        FROM rrf r
        JOIN chunks_ouro c ON c.chunk_id = r.chunk_id
        ORDER BY score_final DESC
        LIMIT ?
        """
        params = [embedding_consulta, *params_filtro, consulta, *params_filtro, top_k]
        rows = self.conn.execute(sql, params).fetchall()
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
            )
            for row in rows
        ]

    def inicializar_e_popular_cursos(self, cursos: list[CursoEstruturado]) -> None:
        """Cria e popula a tabela estruturada cursos_ouro no DuckDB."""
        self.conn.execute("DROP TABLE IF EXISTS cursos_ouro")
        self.conn.execute(
            """
            CREATE TABLE cursos_ouro (
                slug VARCHAR PRIMARY KEY,
                nome VARCHAR NOT NULL,
                campus VARCHAR NOT NULL,
                unidade_academica VARCHAR NOT NULL,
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
            return
        registros = [
            (
                c.slug,
                c.nome,
                c.campus,
                c.unidade_academica,
                c.coordenador,
                c.duracao,
                c.turno,
                c.email,
                str(c.url_curso),
                c.url_ppc_sigaa,
                c.url_emec,
            )
            for c in cursos
        ]
        self.conn.executemany(
            """
            INSERT INTO cursos_ouro VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            registros,
        )

    def buscar_cursos(self, nome_ou_termo: str, campus: str | None = None) -> list[CursoEstruturado]:
        """Consulta cursos estruturados por nome/área e campus opcional."""
        termo = f"%{nome_ou_termo.strip().lower()}%"
        sql = """
        SELECT slug, nome, campus, unidade_academica, coordenador, duracao, turno, email,
               url_curso, url_ppc_sigaa, url_emec
        FROM cursos_ouro
        WHERE lower(nome) LIKE ?
        """
        params: list[object] = [termo]
        if campus:
            sql += " AND lower(campus) = ?"
            params.append(campus.strip().lower())
        sql += " ORDER BY nome, campus"
        rows = self.conn.execute(sql, params).fetchall()
        return [
            CursoEstruturado(
                slug=r[0],
                nome=r[1],
                campus=r[2],
                unidade_academica=r[3],
                coordenador=r[4],
                duracao=r[5],
                turno=r[6],
                email=r[7],
                url_curso=r[8],
                url_ppc_sigaa=r[9],
                url_emec=r[10],
            )
            for r in rows
        ]

    def buscar_cursos_por_texto(self, consulta: str, campus: str | None = None) -> list[CursoEstruturado]:
        """Encontra cursos cujo nome aparece na consulta do usuário (sem acentos)."""
        existe = self.conn.execute(
            "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'cursos_ouro'"
        ).fetchone()[0]
        if not existe:
            return []

        norm_consulta = (
            unicodedata.normalize("NFKD", consulta).encode("ascii", "ignore").decode("ascii").lower()
        )
        sql = (
            "SELECT slug, nome, campus, unidade_academica, coordenador, duracao, turno, email, "
            "url_curso, url_ppc_sigaa, url_emec FROM cursos_ouro"
        )
        params: list[object] = []
        if campus:
            sql += " WHERE lower(campus) = ?"
            params.append(campus.strip().lower())
        rows = self.conn.execute(sql, params).fetchall()

        encontrados: list[CursoEstruturado] = []
        for r in rows:
            nome_norm = (
                unicodedata.normalize("NFKD", r[1]).encode("ascii", "ignore").decode("ascii").lower()
            )
            if nome_norm in norm_consulta:
                encontrados.append(
                    CursoEstruturado(
                        slug=r[0],
                        nome=r[1],
                        campus=r[2],
                        unidade_academica=r[3],
                        coordenador=r[4],
                        duracao=r[5],
                        turno=r[6],
                        email=r[7],
                        url_curso=r[8],
                        url_ppc_sigaa=r[9],
                        url_emec=r[10],
                    )
                )
        return encontrados[:3]
