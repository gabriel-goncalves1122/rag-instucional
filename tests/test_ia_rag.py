import httpx

from ia.cliente_ollama import gerar_resposta_ollama
from ia.prompt_rag import montar_mensagens_rag
from indexacao.repositorio_duckdb import ResultadoBuscaOuro


def test_montar_mensagens_rag_inclui_contexto_e_historico() -> None:
    trecho = ResultadoBuscaOuro(
        chunk_id="faqs__faq_ingressantes__qa_001",
        contexto="faqs",
        slug="faq_ingressantes",
        tipo_conteudo="faq_qa",
        titulo="FAQ – INGRESSANTES",
        secao="Existe trote na UNIFEI?",
        campus="geral",
        texto="O trote dentro dos campi da UNIFEI é proibido.",
        url_fonte="https://prg.unifei.edu.br/faq_ingressantes/",
        score=0.03,
    )
    historico = [{"role": "assistant", "content": "Olá! Como posso ajudar?"}]
    msgs = montar_mensagens_rag("E o trote?", [trecho], historico=historico)

    assert msgs[0]["role"] == "system"
    assert msgs[1] == historico[0]
    assert msgs[2]["role"] == "user"
    assert "https://prg.unifei.edu.br/faq_ingressantes/" in msgs[2]["content"]
    assert "E o trote?" in msgs[2]["content"]


def test_gerar_resposta_ollama_com_mock() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "http://ollama:11434/api/chat"
        return httpx.Response(200, json={"message": {"content": "O trote é proibido."}})

    transporte = httpx.MockTransport(handler)
    with httpx.Client(transport=transporte) as cliente:
        resp = gerar_resposta_ollama(
            mensagens=[{"role": "user", "content": "Existe trote?"}],
            base_url="http://ollama:11434",
            modelo="qwen2.5:3b",
            cliente=cliente,
        )
    assert resp == "O trote é proibido."
