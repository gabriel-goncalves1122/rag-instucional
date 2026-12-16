import asyncio
from dataclasses import dataclass
from pathlib import Path
import ssl
import certifi
import httpx

from core.config import CAMINHO_CERT_ICPEDU


@dataclass(frozen=True)
class ResultadoHttp:
    """Resultado bruto de uma requisição HTTP GET."""

    url: str
    status_code: int
    conteudo: bytes


def criar_contexto_ssl_unifei(caminho_cert_extra: Path | None = CAMINHO_CERT_ICPEDU) -> ssl.SSLContext:
    """Cria SSLContext com raízes certifi e cadeia intermediária ICP-Edu/RNP para domínios UNIFEI."""
    contexto = ssl.create_default_context(cafile=certifi.where())
    if caminho_cert_extra is not None and caminho_cert_extra.exists():
        contexto.load_verify_locations(cafile=str(caminho_cert_extra))
    return contexto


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
