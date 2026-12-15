from prg_rag.processamento.limpeza_documentos import (
    detectar_formato_por_magic_bytes,
    eh_conteudo_valido,
    limpar_texto_documento,
    remover_cabecalhos_rodapes_repetidos,
    resolver_titulo_documento,
)


def test_detectar_formato_por_magic_bytes() -> None:
    assert detectar_formato_por_magic_bytes(b"%PDF-1.4\n...", ".bin") == "pdf"
    assert detectar_formato_por_magic_bytes(b"PK\x03\x04...", ".docx") == "docx"
    assert detectar_formato_por_magic_bytes(b"\xd0\xcf\x11\xe0...", ".doc") == "doc_legado"
    assert detectar_formato_por_magic_bytes(b"<!doctype html>...", ".html") == "html"


def test_eh_conteudo_valido_filtra_curtos_login_e_tabelas_numericas() -> None:
    assert eh_conteudo_valido("Sign in\nto continue to Google Drive" + (" " * 80)) is False
    assert eh_conteudo_valido("Texto muito curto") is False
    assert eh_conteudo_valido("1234567890 123,45 678,90 " * 5) is False
    assert eh_conteudo_valido("Norma de Graduação da UNIFEI estabelece as regras oficiais de matrícula, trancamento e desligamento.") is True


def test_resolver_titulo_documento() -> None:
    assert resolver_titulo_documento("rbo6ji0xalanpmq") == "Norma Disciplinar do Corpo Discente"
    assert resolver_titulo_documento("edital-no-47-2026-unifei") == "Edital No 47 2026 Unifei"


def test_limpar_texto_documento_junta_hifenizacao() -> None:
    bruto = "Uni-\nversidade   Federal\n\n\nde Itajubá"
    assert limpar_texto_documento(bruto) == "Universidade Federal\nde Itajubá"


def test_remover_cabecalhos_rodapes_repetidos() -> None:
    paginas = [
        "MINISTÉRIO DA EDUCAÇÃO\nConteúdo página 1\nPág 1",
        "MINISTÉRIO DA EDUCAÇÃO\nConteúdo página 2\nPág 2",
        "MINISTÉRIO DA EDUCAÇÃO\nConteúdo página 3\nPág 3",
        "MINISTÉRIO DA EDUCAÇÃO\nConteúdo página 4\nPág 4",
    ]
    limpas = remover_cabecalhos_rodapes_repetidos(paginas)
    assert all("MINISTÉRIO DA EDUCAÇÃO" not in p for p in limpas)
    assert "Conteúdo página 1" in limpas[0]
