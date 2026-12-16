from __future__ import annotations

from pathlib import Path
from typing import Self

import duckdb

from core.modelos import ChunkPrata, CursoEstruturado, RegistroNotaCorte
from indexacao.construtor_esquema_duckdb import (
    popular_chunks_rag,
    popular_cursos_snowflake,
    popular_notas_corte,
)
from indexacao.consultas_duckdb import (
    consultar_cursos_estruturados,
    consultar_cursos_por_texto,
    consultar_documentos_por_tema,
    consultar_ranking_notas_corte,
    executar_busca_hibrida,
    executar_consulta_notas_corte,
    listar_cursos_por_filtro,
)
from indexacao.modelos_ouro import NotaCorteConsulta, ResultadoBuscaOuro

__all__ = [
    "NotaCorteConsulta",
    "RepositorioOuroDuckDB",
    "ResultadoBuscaOuro",
]


class RepositorioOuroDuckDB:
    """Casca OO (Context Manager) do repositório Constelação da Camada Ouro em DuckDB."""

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
        """Popula dim_campus, dim_documentos e fato_chunks_rag com índice FTS (BM25)."""
        popular_chunks_rag(self.conn, chunks, embeddings, self._dimensao)

    def inicializar_e_popular_cursos(self, cursos: list[CursoEstruturado]) -> None:
        """Popula as dimensões Snowflake dim_unidades_academicas e dim_cursos."""
        popular_cursos_snowflake(self.conn, cursos)

    def inicializar_e_popular_notas_corte(self, registros: list[RegistroNotaCorte]) -> None:
        """Popula dimensões de processo/modalidade e a tabela Fato fato_notas_corte."""
        popular_notas_corte(self.conn, registros)

    def buscar_hibrido(
        self,
        consulta: str,
        embedding_consulta: list[float],
        top_k: int = 5,
        contexto: str | None = None,
        campus: str | None = None,
        *,
        diversificar_por_doc: bool = True,
    ) -> list[ResultadoBuscaOuro]:
        """Executa busca híbrida (Vetorial + BM25 via RRF ponderado)."""
        return executar_busca_hibrida(
            self.conn,
            consulta,
            embedding_consulta,
            self._dimensao,
            top_k=top_k,
            contexto=contexto,
            campus=campus,
            diversificar_por_doc=diversificar_por_doc,
        )

    def listar_cursos(
        self,
        *,
        campus: str | None = None,
        area_ou_unidade: str | None = None,
        turno: str | None = None,
    ) -> list[CursoEstruturado]:
        """Lista cursos filtrados por campus, área/unidade acadêmica ou turno."""
        return listar_cursos_por_filtro(
            self.conn,
            campus=campus,
            area_ou_unidade=area_ou_unidade,
            turno=turno,
        )

    def consultar_ranking_notas_corte(
        self,
        *,
        ano: int | None = None,
        campus: str | None = None,
        modalidade: str = "AC",
        ordenar_por: str = "nota_corte",
        ordem_desc: bool = True,
        nota_maxima: float | None = None,
        limite: int = 10,
    ) -> list[NotaCorteConsulta]:
        """Consulta comparativa de notas de corte e concorrência."""
        return consultar_ranking_notas_corte(
            self.conn,
            ano=ano,
            campus=campus,
            modalidade=modalidade,
            ordenar_por=ordenar_por,
            ordem_desc=ordem_desc,
            nota_maxima=nota_maxima,
            limite=limite,
        )

    def consultar_documentos(
        self,
        termo: str,
        *,
        contexto: str | None = None,
        ano: int | None = None,
        limite: int = 8,
    ) -> list[dict[str, object]]:
        """Consulta metadados e links de documentos oficiais em dim_documentos."""
        return consultar_documentos_por_tema(
            self.conn,
            termo,
            contexto=contexto,
            ano=ano,
            limite=limite,
        )

    def buscar_cursos(self, nome_ou_termo: str, campus: str | None = None) -> list[CursoEstruturado]:
        """Consulta cursos estruturados em dim_cursos + dim_unidades_academicas."""
        return consultar_cursos_estruturados(self.conn, nome_ou_termo, campus=campus)

    def buscar_cursos_por_texto(
        self,
        consulta: str,
        campus: str | None = None,
        *,
        incluir_cops: bool = False,
    ) -> list[CursoEstruturado]:
        """Encontra cursos cujo nome aparece na consulta do usuário."""
        return consultar_cursos_por_texto(
            self.conn,
            consulta,
            campus=campus,
            incluir_cops=incluir_cops,
        )

    def consultar_notas_corte(
        self,
        curso: str,
        *,
        ano: int | None = None,
        processo: str | None = None,
        modalidade: str | None = None,
        campus: str | None = None,
        limite: int = 30,
    ) -> list[NotaCorteConsulta]:
        """Consulta métricas exatas de notas de corte e concorrência na Constelação."""
        return executar_consulta_notas_corte(
            self.conn,
            curso,
            ano=ano,
            processo=processo,
            modalidade=modalidade,
            campus=campus,
            limite=limite,
        )
