from pathlib import Path

from prg_rag.modelos import ChunkPrata
from prg_rag.ouro.repositorio_vetorial import RepositorioOuroDuckDB


def _criar_chunk(chunk_id: str, contexto: str, titulo: str, texto: str) -> ChunkPrata:
    return ChunkPrata(
        chunk_id=chunk_id,
        contexto=contexto,
        slug="teste",
        tipo_conteudo="faq_qa",
        titulo=titulo,
        secao="Seção",
        texto=texto,
        url_fonte="https://prg.unifei.edu.br/teste/",
        links_referenciados=[],
        hash_conteudo="a" * 64,
        versao_parser="1.0.0",
    )


def test_repositorio_ouro_busca_hibrida_e_read_only(tmp_path: Path) -> None:
    banco = tmp_path / "teste.duckdb"
    chunks = [
        _criar_chunk("c1", "faqs", "SIGAA Ingressante", "Como fazer o primeiro cadastro no SIGAA"),
        _criar_chunk("c2", "normas", "Trancamento", "Regras de suspensão do programa de graduação"),
    ]
    embeddings = [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
    ]

    with RepositorioOuroDuckDB(banco, dimensao=4, read_only=False) as repo:
        repo.inicializar_e_popular(chunks, embeddings)

    with RepositorioOuroDuckDB(banco, dimensao=4, read_only=True) as repo_ro:
        res_sigaa = repo_ro.buscar_hibrido("SIGAA", [0.95, 0.05, 0.0, 0.0], top_k=2)
        assert res_sigaa[0].chunk_id == "c1"

        res_filtrado = repo_ro.buscar_hibrido("programa", [0.0, 1.0, 0.0, 0.0], top_k=2, contexto="normas")
        assert len(res_filtrado) == 1
        assert res_filtrado[0].chunk_id == "c2"
