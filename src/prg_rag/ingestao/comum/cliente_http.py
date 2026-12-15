import asyncio
from dataclasses import dataclass
import httpx


@dataclass(frozen=True)
class ResultadoHttp:
    """Resultado bruto de uma requisição HTTP GET."""

    url: str
    status_code: int
    conteudo: bytes


async def buscar_html_async(
    cliente: httpx.AsyncClient,
    url: str,
    semaforo: asyncio.Semaphore,
) -> ResultadoHttp:
    """Executa GET assíncrono na URL respeitando o limite de concorrência do semáforo."""
    async with semaforo:
        resposta = await cliente.get(url, follow_redirects=True)
        resposta.raise_for_status()
        return ResultadoHttp(
            url=str(resposta.url),
            status_code=resposta.status_code,
            conteudo=resposta.content,
        )
