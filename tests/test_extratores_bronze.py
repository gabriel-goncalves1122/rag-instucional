import asyncio
import hashlib
import json
from pathlib import Path
import httpx
import pytest

from ingestao.extratores.extrator_cops import extrair_cops_para_bronze
from ingestao.extratores.extrator_cursos import extrair_cursos_para_bronze, extrair_links_cursos
from ingestao.extratores.extrator_documentos import extrair_documentos_para_bronze
from ingestao.extratores.extrator_faqs import extrair_faqs_para_bronze
from ingestao.extratores.extrator_institucional import extrair_institucional_para_bronze
from ingestao.extratores.extrator_servicos import extrair_servicos_para_bronze
from ingestao.extratores.extrator_tutoriais import extrair_tutoriais_para_bronze
from core.modelos import MetadadosBronze


def test_extrair_faqs_para_bronze_idempotente_e_adiciona_na_lista(tmp_path: Path) -> None:
    destino = tmp_path / "faqs"
    fontes_teste = {"faq_teste": "https://prg.unifei.edu.br/faq_teste/"}
    corpo_v1 = b"<html><body><h1>FAQ v1</h1></body></html>"
    corpo_v2 = b"<html><body><h1>FAQ v2</h1></body></html>"
    respostas = iter([corpo_v1, corpo_v1, corpo_v2])

    transporte = httpx.MockTransport(lambda req: httpx.Response(200, content=next(respostas)))

    async def rodar() -> None:
        async with httpx.AsyncClient(transport=transporte) as cliente:
            await extrair_faqs_para_bronze(diretorio_saida=destino, cliente=cliente, fontes=fontes_teste)
            await extrair_faqs_para_bronze(diretorio_saida=destino, cliente=cliente, fontes=fontes_teste)
            await extrair_faqs_para_bronze(diretorio_saida=destino, cliente=cliente, fontes=fontes_teste)

    asyncio.run(rodar())

    prov_path = destino / "faqs__proveniencia.json"
    assert prov_path.exists()
    registros = [MetadadosBronze.model_validate(item) for item in json.loads(prov_path.read_text(encoding="utf-8"))]
    assert len(registros) == 2
    assert registros[0].sha256 == hashlib.sha256(corpo_v1).hexdigest()
    assert registros[1].sha256 == hashlib.sha256(corpo_v2).hexdigest()


def test_extrair_links_cursos_filtra_listagens() -> None:
    html = """
    <a href="https://prg.unifei.edu.br/cursos/cursos-itajuba/">Listagem</a>
    <a href="https://prg.unifei.edu.br/cursos/ciencia-da-computacao/">CC</a>
    <a href="https://prg.unifei.edu.br/cursos/engenharia-mecanica/">Mec</a>
    """
    links = extrair_links_cursos(html)
    assert links == {
        "ciencia-da-computacao": "https://prg.unifei.edu.br/cursos/ciencia-da-computacao/",
        "engenharia-mecanica": "https://prg.unifei.edu.br/cursos/engenharia-mecanica/",
    }


def test_extrair_cursos_baixa_listagem_e_individuais(tmp_path: Path) -> None:
    destino = tmp_path / "cursos"
    fontes_teste = {"cursos-itajuba": "https://prg.unifei.edu.br/cursos/cursos-itajuba/"}

    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/cursos-itajuba/"):
            return httpx.Response(200, content=b'<a href="https://prg.unifei.edu.br/cursos/administracao/">Adm</a>')
        return httpx.Response(200, content=b"<html>Curso Individual</html>")

    transporte = httpx.MockTransport(handler)

    async def rodar() -> list[MetadadosBronze]:
        async with httpx.AsyncClient(transport=transporte) as cliente:
            return await extrair_cursos_para_bronze(diretorio_saida=destino, cliente=cliente, fontes=fontes_teste)

    resultados = asyncio.run(rodar())
    assert len(resultados) == 2
    assert (destino / "cursos__cursos-itajuba.html").exists()
    assert (destino / "cursos_individuais__administracao.html").exists()


@pytest.mark.parametrize(
    ("extrator", "contexto_esperado"),
    [
        (extrair_documentos_para_bronze, "documentos"),
        (extrair_cops_para_bronze, "cops"),
        (extrair_servicos_para_bronze, "servicos"),
        (extrair_tutoriais_para_bronze, "tutoriais"),
        (extrair_institucional_para_bronze, "institucional"),
    ],
)
def test_demais_extratores_bronze(tmp_path: Path, extrator, contexto_esperado: str) -> None:
    destino = tmp_path / contexto_esperado
    fontes_teste = {"pagina": f"https://prg.unifei.edu.br/{contexto_esperado}/"}
    transporte = httpx.MockTransport(lambda req: httpx.Response(200, content=b"<html>OK</html>"))

    async def rodar() -> list[MetadadosBronze]:
        async with httpx.AsyncClient(transport=transporte) as cliente:
            return await extrator(diretorio_saida=destino, cliente=cliente, fontes=fontes_teste)

    resultados = asyncio.run(rodar())
    assert len(resultados) == 1
    assert resultados[0].contexto == contexto_esperado
    assert (destino / f"{contexto_esperado}__pagina.html").exists()


def test_extrator_lanca_erro_em_falha_http(tmp_path: Path) -> None:
    fontes_teste = {"faq_erro": "https://prg.unifei.edu.br/faq_erro/"}
    transporte = httpx.MockTransport(lambda req: httpx.Response(404))

    async def rodar() -> None:
        async with httpx.AsyncClient(transport=transporte) as cliente:
            await extrair_faqs_para_bronze(diretorio_saida=tmp_path, cliente=cliente, fontes=fontes_teste)

    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(rodar())
