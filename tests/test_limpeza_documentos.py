from processamento.limpeza_documentos import (
    detectar_formato_por_magic_bytes,
    eh_conteudo_valido,
    extrair_ano_vigencia,
    limpar_texto_documento,
    remover_cabecalhos_rodapes_repetidos,
    resolver_titulo_documento,
    segmentar_por_estrutura_normativa,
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
    assert eh_conteudo_valido("Ao(s) ____ dia(s) do mês ____ na cidade de ____ para estágio obrigatório." + (" " * 20)) is False
    assert eh_conteudo_valido("Norma de Graduação da UNIFEI estabelece as regras oficiais de matrícula, trancamento e desligamento.") is True


def test_resolver_titulo_documento() -> None:
    assert resolver_titulo_documento("rbo6ji0xalanpmq") == "Norma Disciplinar do Corpo Discente"
    assert resolver_titulo_documento("edital-no-47-2026-unifei") == "Edital No 47 2026 Unifei"
    titulo_cal = resolver_titulo_documento(
        "acesse-09edfd",
        "06/11/2026\nMINISTÉRIO DA EDUCAÇÃO\n# [Calendário Didático da Graduação - 2027]\nJaneiro",
    )
    assert titulo_cal == "Calendário Didático da Graduação - 2027"

    titulo_in = resolver_titulo_documento(
        "instrucao-normativa-a1d755",
        "INSTRUÇÃO NORMATIVA PRG Nº 07,\nDE 03 DE DEZEMBRO DE 2025\nEstabelece\nas orientações\npara o desligamento de curso.",
    )
    assert titulo_in.startswith("INSTRUÇÃO NORMATIVA PRG Nº 07 — Estabelece as orientações")
    assert "desligamento" in titulo_in.lower()


def test_limpar_texto_documento_junta_hifenizacao() -> None:
    bruto = (
        "06/11/2026, 13:36\n"
        "sipac.unifei.edu.br/sipac/protocolo\n"
        "CAPÍTULO I .................................................... 2\n"
        "Uni-\nversidade   Federal\nde Itajubá"
    )
    assert limpar_texto_documento(bruto) == "Universidade Federal de Itajubá"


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


def test_extrair_ano_vigencia_e_segmentacao_normativa() -> None:
    assert extrair_ano_vigencia("resolucao-cepead-no-17-de-29-de-dezembro-de-2025", "Norma") == 2025
    texto = (
        "CAPÍTULO I\n"
        "DAS DISPOSIÇÕES GERAIS\n"
        + "\n".join(f"Art. {i}º Regra número {i} da graduação da UNIFEI com texto explicativo." for i in range(1, 25))
    )
    segmentos = segmentar_por_estrutura_normativa(texto, max_chars=300, overlap=30)
    assert len(segmentos) > 1
    assert segmentos[0][0].startswith("CAPÍTULO I")
