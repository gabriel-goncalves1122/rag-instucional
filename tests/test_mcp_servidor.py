from pathlib import Path
import httpx

from ia import mcp_servidor
from indexacao.repositorio_duckdb import RepositorioOuroDuckDB
from core.modelos import ChunkPrata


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
