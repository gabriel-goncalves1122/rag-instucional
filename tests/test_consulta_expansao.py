from indexacao.consulta_expansao import (
    contextualizar_consulta,
    decompor_consulta_composta,
    detectar_campi_na_consulta,
    detectar_campus_na_consulta,
    expandir_consulta,
    filtrar_trechos_relevantes,
    houve_troca_de_assunto_semantica,
    selecionar_trechos_diversos,
    tem_anafora_explicita,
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
    assert contextualizar_consulta("Mudando de assunto: posso pedir regime domiciliar?", historico) == "Mudando de assunto: posso pedir regime domiciliar?"


def test_houve_troca_de_assunto_semantica() -> None:
    assert houve_troca_de_assunto_semantica([1.0, 0.0, 0.0], [0.0, 1.0, 0.0]) is True
    assert houve_troca_de_assunto_semantica([0.9, 0.1, 0.0], [0.85, 0.15, 0.0]) is False


def test_filtrar_trechos_relevantes() -> None:
    t1 = ResultadoBuscaOuro("1", "c", "s", "t", "T1", "S", "geral", "txt", "https://a", 1.0)
    t2 = ResultadoBuscaOuro("2", "c", "s", "t", "T2", "S", "geral", "txt", "https://b", 0.7)
    t3 = ResultadoBuscaOuro("3", "c", "s", "t", "T3", "S", "geral", "txt", "https://c", 0.2)
    res = filtrar_trechos_relevantes([t1, t2, t3], minimo=2, fator_corte=0.45)
    assert [t.chunk_id for t in res] == ["1", "2"]

    t_tcc = ResultadoBuscaOuro("4", "normas", "tcc", "documento_pdf", "Instrução Normativa TCC", "TCC2", "geral", "Regras do TCC2.", "https://tcc", 0.9)
    t_sisu = ResultadoBuscaOuro("5", "faqs", "sisu", "faq_qa", "FAQ SISU", "Vagas", "geral", "Regras do SISU.", "https://sisu", 0.6)
    res_lex = filtrar_trechos_relevantes([t_tcc, t_sisu], minimo=1, pergunta="Como funciona o TCC2?")
    assert [t.chunk_id for t in res_lex] == ["4"]


def test_tem_anafora_explicita() -> None:
    assert tem_anafora_explicita("E esse curso é muito concorrido no SISU?") is True
    assert tem_anafora_explicita("E em Itabira?") is True
    assert tem_anafora_explicita("Como funciona o Seriado?") is False
    assert tem_anafora_explicita("E se eu concluir tudo, posso pedir colação extraordinária e diploma?") is False


def test_expandir_consulta_sinonimos_coloquiais() -> None:
    assert "restaurante universitário RU" in expandir_consulta("Bandeijao de Itabira funciona que horas?")
    assert "desligamento" in expandir_consulta("Como faço pra não jubilar?")
    assert "frequência" in expandir_consulta("Quantas faltas reprovam?")
    assert "2ª via" in expandir_consulta("Perdi meu diploma, como tiro outro?")


def test_detectar_campus_na_consulta() -> None:
    assert detectar_campus_na_consulta("Ciência da Computação em Itajubá") == "itajuba"
    assert detectar_campus_na_consulta("Engenharia em Itabira") == "itabira"
    assert detectar_campus_na_consulta("O que é o Seriado?") is None
    assert detectar_campus_na_consulta("Ciência da Computação em Itajubá ou Itabira?") is None
    assert detectar_campi_na_consulta("Ciência da Computação em Itajubá ou Itabira?") == ["itajuba", "itabira"]


def test_decompor_consulta_composta() -> None:
    simples = "O que é o Seriado?"
    assert decompor_consulta_composta(simples) == [simples]

    composta = "A UNIFEI oferece auxílio moradia pela PRAPE e posso fazer estágio remunerado ao mesmo tempo?"
    subs = decompor_consulta_composta(composta)
    assert len(subs) == 3
    assert subs[0] == composta


def test_selecionar_trechos_diversos_prioriza_urls_distintas() -> None:
    trechos = [
        _trecho("c1", "https://a.com"),
        _trecho("c2", "https://a.com"),
        _trecho("c3", "https://b.com"),
        _trecho("c4", "https://c.com"),
    ]
    selecionados = selecionar_trechos_diversos(trechos, limite=3)
    assert [t.chunk_id for t in selecionados] == ["c1", "c3", "c4"]
