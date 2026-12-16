from collections.abc import Iterator
import json
import httpx


def gerar_resposta_ollama(
    mensagens: list[dict[str, str]],
    base_url: str,
    modelo: str,
    cliente: httpx.Client,
    temperatura: float = 0.1,
    num_predict: int = 900,
    num_ctx: int = 2048,
) -> str:
    """Envia mensagens para a API /api/chat do Ollama e retorna o conteúdo da resposta."""
    url = f"{base_url.rstrip('/')}/api/chat"
    payload = {
        "model": modelo,
        "messages": mensagens,
        "stream": False,
        "options": {
            "temperature": temperatura,
            "top_p": 0.85,
            "repeat_penalty": 1.1,
            "num_predict": num_predict,
            "num_ctx": num_ctx,
        },
    }
    resposta = cliente.post(url, json=payload)
    resposta.raise_for_status()
    dados = resposta.json()
    return str(dados["message"]["content"]).strip()


def gerar_resposta_ollama_stream(
    mensagens: list[dict[str, str]],
    base_url: str,
    modelo: str,
    cliente: httpx.Client,
    temperatura: float = 0.1,
    num_predict: int = 900,
    num_ctx: int = 2048,
) -> Iterator[str]:
    """Faz streaming de tokens da API /api/chat do Ollama."""
    url = f"{base_url.rstrip('/')}/api/chat"
    payload = {
        "model": modelo,
        "messages": mensagens,
        "stream": True,
        "options": {
            "temperature": temperatura,
            "top_p": 0.85,
            "repeat_penalty": 1.1,
            "num_predict": num_predict,
            "num_ctx": num_ctx,
        },
    }
    with cliente.stream("POST", url, json=payload) as resposta:
        resposta.raise_for_status()
        for linha in resposta.iter_lines():
            if not linha:
                continue
            dados = json.loads(linha)
            token = dados.get("message", {}).get("content", "")
            if token:
                yield token
