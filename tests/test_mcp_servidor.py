from pathlib import Path
import httpx

from ia import mcp_servidor
from indexacao.repositorio_duckdb import RepositorioOuroDuckDB
from core.modelos import ChunkPrata, CursoEstruturado, RegistroNotaCorte


def _popular_banco_teste(banco: Path) -> None:
    chunk = ChunkPrata(
        chunk_id="faqs__faq_ingressantes__qa_001",
        contexto="faqs",
        slug="faq_ingressantes",
        tipo_conteudo="faq_qa",
        titulo="FAQ – INGRESSANTES",
        secao="Existe trote na UNIFEI?",
        texto="O trote dentro dos campi da UNIFEI é proibido.",
        url_fonte="https://prg.unifei.edu.br/faq_ingressantes/",
        links_referenciados=[],
        hash_conteudo="a" * 64,
        versao_parser="1.0.0",
    )
    with RepositorioOuroDuckDB(banco, dimensao=4, read_only=False) as repo:
        repo.inicializar_e_popular([chunk], [[1.0, 0.0, 0.0, 0.0]])
        repo.inicializar_e_popular_cursos(
            [
                CursoEstruturado(
                    slug="ciencia-da-computacao",
                    nome="Ciência da Computação",
                    campus="itajuba",
                    unidade_academica="IMC",
                    coordenador="Prof",
                    duracao="8 semestres",
                    turno="Integral",
                    email="cco@unifei.edu.br",
                    url_curso="https://prg.unifei.edu.br/cursos/ciencia-da-computacao/",
                )
            ]
        )
        repo.inicializar_e_popular_notas_corte(
            [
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
        )


def test_mcp_buscar_e_responder_com_duckdb_temporario(tmp_path: Path, monkeypatch) -> None:
    banco = tmp_path / "ouro_teste.duckdb"
    _popular_banco_teste(banco)

    monkeypatch.setattr(mcp_servidor, "CAMINHO_BANCO_OURO", banco)
    monkeypatch.setattr(mcp_servidor, "DIMENSAO_EMBEDDING", 4)
    monkeypatch.setattr(mcp_servidor, "gerar_embedding_consulta", lambda *_: [1.0, 0.0, 0.0, 0.0])

    transporte = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"message": {"content": "O trote é proibido na UNIFEI."}})
    )
    monkeypatch.setattr(mcp_servidor, "_obter_cliente_ollama", lambda: httpx.Client(transport=transporte))

    trechos = mcp_servidor.buscar_base_prg("Existe trote?", top_k=1)
    assert len(trechos) == 1
    assert trechos[0].url_fonte == "https://prg.unifei.edu.br/faq_ingressantes/"

    resp = mcp_servidor.responder_duvida_prg("Existe trote?")
    assert "proibido" in resp.resposta
    assert "https://prg.unifei.edu.br/faq_ingressantes/" in resp.fontes


def test_mcp_indicar_setor_atendimento() -> None:
    assert "deg" in mcp_servidor.indicar_setor_atendimento("matrícula", campus="Itabira")["url"]
    assert "cops" in mcp_servidor.indicar_setor_atendimento("SISU", campus="Itajubá")["url"]


def test_mcp_consultar_notas_corte_e_roteamento(tmp_path: Path, monkeypatch) -> None:
    banco = tmp_path / "ouro_notas.duckdb"
    _popular_banco_teste(banco)

    monkeypatch.setattr(mcp_servidor, "CAMINHO_BANCO_OURO", banco)
    monkeypatch.setattr(mcp_servidor, "DIMENSAO_EMBEDDING", 4)
    monkeypatch.setattr(mcp_servidor, "gerar_embedding_consulta", lambda *_: [1.0, 0.0, 0.0, 0.0])

    notas = mcp_servidor.consultar_notas_corte("Ciência da Computação", ano=2026, modalidade="AC")
    assert len(notas) == 1
    assert notas[0].nota_corte == 782.33

    trechos = mcp_servidor._buscar_trechos_diversos("Qual foi a nota de corte de Ciência da Computação em Itajubá?")
    assert any(t.tipo_conteudo == "fato_notas_corte" and "782.33" in t.texto for t in trechos)

    ano, mod = mcp_servidor._extrair_filtros_nota_corte("Qual a nota de corte em 2026 na cota LB_EP?")
    assert ano == 2026
    assert mod == "LB_EP"


def test_mcp_cache_normalizado_e_troca_assunto(tmp_path: Path, monkeypatch) -> None:
    banco = tmp_path / "ouro_cache.duckdb"
    _popular_banco_teste(banco)
    mcp_servidor._CACHE_RESPOSTAS.clear()

    monkeypatch.setattr(mcp_servidor, "CAMINHO_BANCO_OURO", banco)
    monkeypatch.setattr(mcp_servidor, "DIMENSAO_EMBEDDING", 4)
    monkeypatch.setattr(mcp_servidor, "RERANKER_ATIVO", False)
    monkeypatch.setattr(mcp_servidor, "gerar_embedding_consulta", lambda *_: [1.0, 0.0, 0.0, 0.0])

    chamadas = {"ollama": 0}

    def _fake_ollama(req: httpx.Request) -> httpx.Response:
        chamadas["ollama"] += 1
        return httpx.Response(200, json={"message": {"content": "O trote é proibido."}})

    monkeypatch.setattr(mcp_servidor, "_obter_cliente_ollama", lambda: httpx.Client(transport=httpx.MockTransport(_fake_ollama)))

    r1 = mcp_servidor.responder_duvida_prg("Existe trote na UNIFEI?")
    r2 = mcp_servidor.responder_duvida_prg(
        "existe trote na unifei",
        historico=[{"role": "user", "content": "Quais cursos existem em Pouso Alegre?"}, {"role": "assistant", "content": "Engenharia de Software."}],
    )
    assert r1.resposta == r2.resposta
    assert chamadas["ollama"] == 1
