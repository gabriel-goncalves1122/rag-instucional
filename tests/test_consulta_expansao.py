from indexacao.consulta_expansao import (
    contextualizar_consulta,
    detectar_campus_na_consulta,
    expandir_consulta,
    selecionar_trechos_diversos,
)
from indexacao.repositorio_duckdb import ResultadoBuscaOuro


def _trecho(cid: str, url: str) -> ResultadoBuscaOuro:
    return ResultadoBuscaOuro(
        chunk_id=cid,
        contexto="faqs",
        slug="teste",
        tipo_conteudo="faq_qa",
        titulo="T",
        secao="S",
        campus="geral",
        texto="Texto",
        url_fonte=url,
        score=0.1,
    )


def test_expandir_consulta_adiciona_sinonimos() -> None:
    expandida = expandir_consulta("Como funciona o bandejão?")
    assert "restaurante universitário RU" in expandida
    assert expandir_consulta("Qual o horário da biblioteca?") == "Qual o horário da biblioteca?"


def test_contextualizar_consulta_combina_historico_em_pergunta_curta() -> None:
    historico = [
        {"role": "user", "content": "O que é o Seriado?"},
        {"role": "assistant", "content": "É um processo seletivo em 3 etapas."},
    ]
    assert contextualizar_consulta("e segunda etapa é igual?", historico) == "O que é o Seriado? — e segunda etapa é igual?"
    assert contextualizar_consulta("Como faço o primeiro cadastro no SIGAA?", historico) == "Como faço o primeiro cadastro no SIGAA?"
    assert contextualizar_consulta("O que é o Seriado?", None) == "O que é o Seriado?"


def test_detectar_campus_na_consulta() -> None:
    assert detectar_campus_na_consulta("Ciência da Computação em Itajubá") == "itajuba"
    assert detectar_campus_na_consulta("Engenharia em Itabira") == "itabira"
    assert detectar_campus_na_consulta("O que é o Seriado?") is None


def test_selecionar_trechos_diversos_prioriza_urls_distintas() -> None:
    trechos = [
        _trecho("c1", "https://a.com"),
        _trecho("c2", "https://a.com"),
        _trecho("c3", "https://b.com"),
        _trecho("c4", "https://c.com"),
    ]
    selecionados = selecionar_trechos_diversos(trechos, limite=3)
    assert [t.chunk_id for t in selecionados] == ["c1", "c3", "c4"]
