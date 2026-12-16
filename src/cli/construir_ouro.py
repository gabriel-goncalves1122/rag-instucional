import logging
from pathlib import Path
import time

import duckdb

from core.config import (
    CAMINHO_BANCO_OURO,
    DIMENSAO_EMBEDDING,
    DIRETORIO_PRATA,
    MODELO_EMBEDDING,
)
from core.logging_config import configurar_logging
from core.modelos import ChunkPrata, CursoEstruturado, RegistroNotaCorte
from indexacao.embedder import gerar_embeddings_lote
from indexacao.repositorio_duckdb import RepositorioOuroDuckDB

logger = logging.getLogger(__name__)

_DATASETS_PRINCIPAIS_PRATA: tuple[Path, ...] = (
    Path("faqs/chunks_faqs.jsonl"),
    Path("paginas/chunks_paginas.jsonl"),
    Path("normas/chunks_normas.jsonl"),
    Path("editais/chunks_editais.jsonl"),
    Path("servicos/chunks_servicos.jsonl"),
    Path("calendarios/chunks_calendarios.jsonl"),
    Path("tutoriais/chunks_tutoriais.jsonl"),
)


def carregar_chunks_prata(diretorio_prata: Path) -> list[ChunkPrata]:
    """Carrega os chunks selecionados da Camada Prata (excluindo atos_cursos)."""
    chunks: list[ChunkPrata] = []
    for rel_path in _DATASETS_PRINCIPAIS_PRATA:
        arquivo = diretorio_prata / rel_path
        if not arquivo.exists():
            logger.warning("[ouro] Dataset Prata ausente: %s", arquivo)
            continue
        linhas = [l for l in arquivo.read_text(encoding="utf-8").splitlines() if l.strip()]
        chunks.extend(ChunkPrata.model_validate_json(linha) for linha in linhas)
    return chunks


def carregar_cursos_prata(diretorio_prata: Path) -> list[CursoEstruturado]:
    """Carrega os cursos estruturados da Camada Prata."""
    arquivo = diretorio_prata / "cursos" / "cursos_estruturados.jsonl"
    if not arquivo.exists():
        logger.warning("[ouro] Cursos estruturados ausentes: %s", arquivo)
        return []
    linhas = [l for l in arquivo.read_text(encoding="utf-8").splitlines() if l.strip()]
    return [CursoEstruturado.model_validate_json(linha) for linha in linhas]


def carregar_notas_corte_prata(diretorio_prata: Path) -> list[RegistroNotaCorte]:
    """Carrega registros estruturados de notas de corte do Parquet na Prata."""
    arquivo = diretorio_prata / "cops" / "notas_corte.parquet"
    if not arquivo.exists():
        logger.warning("[ouro] Parquet de notas de corte ausente: %s", arquivo)
        return []
    with duckdb.connect(":memory:") as conn:
        rows = conn.execute(
            """
            SELECT ano, processo, campus, curso, vagas, candidatos,
                   relacao_cand_vaga, modalidade, nota_corte, url_fonte, slug_origem
            FROM read_parquet(?)
            """,
            [str(arquivo)],
        ).fetchall()
    return [
        RegistroNotaCorte(
            ano=r[0],
            processo=r[1],
            campus=r[2],
            curso=r[3],
            vagas=r[4],
            candidatos=r[5],
            relacao_cand_vaga=r[6],
            modalidade=r[7],
            nota_corte=r[8],
            url_fonte=r[9],
            slug_origem=r[10],
        )
        for r in rows
    ]


def executar() -> None:
    """Constrói o índice híbrido + esquema Constelação da Camada Ouro de forma atômica."""
    configurar_logging()
    inicio = time.perf_counter()

    chunks_brutos = carregar_chunks_prata(DIRETORIO_PRATA)
    chunks_unicos = list({c.chunk_id: c for c in chunks_brutos}.values())
    if len(chunks_unicos) != len(chunks_brutos):
        logger.warning(
            "[ouro] %d chunks com chunk_id duplicado deduplicados antes da indexação",
            len(chunks_brutos) - len(chunks_unicos),
        )
    chunks = chunks_unicos
    cursos = carregar_cursos_prata(DIRETORIO_PRATA)
    notas_corte = carregar_notas_corte_prata(DIRETORIO_PRATA)
    logger.info(
        "[ouro] %d chunks, %d cursos e %d notas de corte carregados da Prata",
        len(chunks),
        len(cursos),
        len(notas_corte),
    )

    textos = [f"{c.titulo}\n{c.secao}\n{c.texto}" for c in chunks]
    embeddings = gerar_embeddings_lote(textos, modelo_nome=MODELO_EMBEDDING, batch_size=64)
    logger.info("[ouro] Embeddings gerados (%s, dim=%d)", MODELO_EMBEDDING, DIMENSAO_EMBEDDING)

    banco_tmp = CAMINHO_BANCO_OURO.with_suffix(".duckdb.tmp")
    banco_tmp.unlink(missing_ok=True)

    with RepositorioOuroDuckDB(banco_tmp, dimensao=DIMENSAO_EMBEDDING, read_only=False) as repo:
        repo.inicializar_e_popular(chunks, embeddings)
        repo.inicializar_e_popular_cursos(cursos)
        repo.inicializar_e_popular_notas_corte(notas_corte)

    banco_tmp.replace(CAMINHO_BANCO_OURO)
    logger.info(
        "Camada Ouro concluída: %d chunks, %d cursos e %d notas indexados em %.2fs -> %s",
        len(chunks),
        len(cursos),
        len(notas_corte),
        time.perf_counter() - inicio,
        CAMINHO_BANCO_OURO,
    )


if __name__ == "__main__":
    executar()
