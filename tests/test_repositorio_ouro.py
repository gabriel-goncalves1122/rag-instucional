from pathlib import Path

from core.modelos import ChunkPrata, CursoEstruturado, RegistroNotaCorte
from indexacao.repositorio_duckdb import RepositorioOuroDuckDB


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


def test_repositorio_ouro_constelacao_cursos_e_notas_corte(tmp_path: Path) -> None:
    banco = tmp_path / "constelacao.duckdb"
    chunks = [
        ChunkPrata(
            chunk_id="c1",
            contexto="faqs",
            slug="ingressantes",
            tipo_conteudo="faq_qa",
            titulo="FAQ Ingressantes",
            secao="Cadastro SIGAA",
            campus="geral",
            texto="Use o portal do SIGAA para realizar o autocadastro.",
            url_fonte="https://prg.unifei.edu.br/faq_ingressantes/",
            links_referenciados=["https://sigaa.unifei.edu.br/"],
            hash_conteudo="b" * 64,
            versao_parser="2.0.0",
            ano_vigencia=2026,
        )
    ]
    cursos = [
        CursoEstruturado(
            slug="ciencia-da-computacao",
            nome="Ciência da Computação",
            campus="itajuba",
            unidade_academica="IMC - Instituto de Matemática e Computação",
            coordenador="Prof. Teste",
            duracao="8 semestres",
            turno="Integral",
            email="cco@unifei.edu.br",
            url_curso="https://prg.unifei.edu.br/cursos/ciencia-da-computacao/",
        )
    ]
    notas = [
        RegistroNotaCorte(
            ano=2026,
            processo="sisu",
            campus="itajuba",
            curso="Ciência da Computação",
            vagas=24,
            candidatos=286,
            relacao_cand_vaga=11.92,
            modalidade="AC",
            nota_corte=782.33,
            slug_origem="69edfwut8deej7v",
        )
    ]

    with RepositorioOuroDuckDB(banco, dimensao=4, read_only=False) as repo:
        repo.inicializar_e_popular(chunks, [[1.0, 0.0, 0.0, 0.0]])
        repo.inicializar_e_popular_cursos(cursos)
        repo.inicializar_e_popular_notas_corte(notas)

    with RepositorioOuroDuckDB(banco, dimensao=4, read_only=True) as repo_ro:
        res_chunks = repo_ro.buscar_hibrido("autocadastro SIGAA", [1.0, 0.0, 0.0, 0.0], top_k=1)
        assert res_chunks[0].links_referenciados == ("https://sigaa.unifei.edu.br/",)
        assert res_chunks[0].ano_vigencia == 2026

        res_cursos = repo_ro.buscar_cursos("Computação", campus="itajuba")
        assert len(res_cursos) == 1
        assert "IMC" in res_cursos[0].unidade_academica

        res_notas = repo_ro.consultar_notas_corte("Ciência da Computação", ano=2026, modalidade="AC")
        assert len(res_notas) == 1
        assert res_notas[0].nota_corte == 782.33
        assert res_notas[0].relacao_cand_vaga == 11.92

    # Garante casamento canônico de nomes com parênteses/sufixo Presencial
    with RepositorioOuroDuckDB(banco, dimensao=4, read_only=False) as repo:
        repo.inicializar_e_popular_cursos(
            [
                CursoEstruturado(
                    slug="fisica-bacharelado",
                    nome="Física Bacharelado",
                    campus="itajuba",
                    unidade_academica="IFQ - Instituto de Física e Química",
                    url_curso="https://prg.unifei.edu.br/cursos/fisica-bacharelado/",
                )
            ]
        )
        repo.inicializar_e_popular_notas_corte(
            [
                RegistroNotaCorte(
                    ano=2024,
                    processo="sisu",
                    campus="itajuba",
                    curso="Física (Bacharelado)",
                    modalidade="AC",
                    nota_corte=620.5,
                    slug_origem="9qapm8ouhmeiuyz",
                )
            ]
        )
    with RepositorioOuroDuckDB(banco, dimensao=4, read_only=True) as repo_ro:
        assert len(repo_ro.consultar_notas_corte("Física Bacharelado", ano=2024)) == 1
        qtd_cops = repo_ro.conn.execute("SELECT COUNT(*) FROM dim_cursos WHERE slug LIKE 'cops-%'").fetchone()[0]
        assert qtd_cops == 0

        lista = repo_ro.listar_cursos(campus="itajuba", area_ou_unidade="IFQ")
        assert len(lista) == 1
        assert lista[0].nome == "Física Bacharelado"

        ranking = repo_ro.consultar_ranking_notas_corte(ano=2024, campus="itajuba", modalidade="AC")
        assert len(ranking) == 1
        assert ranking[0].nota_corte == 620.5

        docs = repo_ro.consultar_documentos("Ingressantes")
        assert len(docs) == 1
        assert docs[0]["links_referenciados"] == ["https://sigaa.unifei.edu.br/"]


def test_repositorio_ouro_bonus_titulo_sem_acento(tmp_path: Path) -> None:
    banco = tmp_path / "acentos.duckdb"
    chunks = [
        _criar_chunk("c_adm", "cursos_individuais", "Administração", "Curso presencial em Itajubá."),
        _criar_chunk("c_outro", "tutoriais", "E-mail Institucional", "Acesse seu e-mail institucional."),
    ]
    with RepositorioOuroDuckDB(banco, dimensao=4, read_only=False) as repo:
        repo.inicializar_e_popular(chunks, [[0.5, 0.5, 0.0, 0.0], [0.5, 0.5, 0.0, 0.0]])

    with RepositorioOuroDuckDB(banco, dimensao=4, read_only=True) as repo_ro:
        res = repo_ro.buscar_hibrido("administracao", [0.5, 0.5, 0.0, 0.0], top_k=2)
        assert res[0].chunk_id == "c_adm"
