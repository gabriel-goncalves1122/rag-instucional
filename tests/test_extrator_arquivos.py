import asyncio
import json
from pathlib import Path
import httpx

from prg_rag.ingestao.comum.descoberta_documentos import (
    detectar_extensao,
    extrair_links_documentos_filtrados,
    normalizar_url_download,
    salvar_documentos_bronze,
)


def test_normalizar_url_download() -> None:
    assert (
        normalizar_url_download("https://owncloud.unifei.edu.br/index.php/s/RBO6Ji0xALAnpMQ")
        == "https://owncloud.unifei.edu.br/index.php/s/RBO6Ji0xALAnpMQ/download"
    )
    assert (
        normalizar_url_download("https://drive.google.com/file/d/1fOEjBg04j3kAlMu-aEkKXTzUQCjj5eHr/view")
        == "https://drive.google.com/uc?export=download&id=1fOEjBg04j3kAlMu-aEkKXTzUQCjj5eHr"
    )
    assert (
        normalizar_url_download("https://docs.google.com/document/d/1B_k8ejGARryJQ0gKlE95MUOPKasF2kTX/edit")
        == "https://docs.google.com/document/d/1B_k8ejGARryJQ0gKlE95MUOPKasF2kTX/export?format=pdf"
    )


def test_detectar_extensao() -> None:
    assert detectar_extensao('attachment; filename="norma.pdf"', "application/octet-stream") == ".pdf"
    assert detectar_extensao(None, "application/pdf") == ".pdf"
    assert detectar_extensao(None, "text/html; charset=utf-8") == ".html"


def test_extrair_links_documentos_filtrados_ignora_resultados_e_provas() -> None:
    html = """
    <a href="https://drive.unifei.edu.br/index.php/s/edital123">Edital SISU 86/2026</a>
    <a href="https://drive.unifei.edu.br/index.php/s/gabarito123">Gabarito Final</a>
    <a href="https://drive.unifei.edu.br/index.php/s/prova123">Caderno de Prova</a>
    <a href="https://drive.unifei.edu.br/index.php/s/res123">Resultado Final Aprovados</a>
    <a href="https://owncloud.unifei.edu.br/index.php/s/norma123">Norma Disciplinar</a>
    """
    links = extrair_links_documentos_filtrados(html)
    assert links == {
        "edital-sisu-86-2026": "https://drive.unifei.edu.br/index.php/s/edital123",
        "norma-disciplinar": "https://owncloud.unifei.edu.br/index.php/s/norma123",
    }


def test_salvar_documentos_bronze_tolera_falha_e_salva_proveniencia(tmp_path: Path) -> None:
    fontes = {
        "norma_ok": "https://owncloud.unifei.edu.br/index.php/s/ABC",
        "norma_erro": "https://owncloud.unifei.edu.br/index.php/s/XYZ",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if "ABC" in str(request.url):
            return httpx.Response(200, content=b"%PDF-1.4 fake", headers={"content-type": "application/pdf"})
        return httpx.Response(404)

    transporte = httpx.MockTransport(handler)

    async def rodar():
        async with httpx.AsyncClient(transport=transporte) as cliente:
            return await salvar_documentos_bronze(
                contexto="documentos",
                fontes=fontes,
                diretorio_saida=tmp_path,
                cliente=cliente,
            )

    resultados = asyncio.run(rodar())
    assert len(resultados) == 1
    assert (tmp_path / "documentos_doc__norma_ok.pdf").exists()
    prov = json.loads((tmp_path / "documentos_arquivos__proveniencia.json").read_text(encoding="utf-8"))
    assert len(prov) == 1
