from ia.prompt_rag import formatar_contexto_trechos, montar_mensagens_rag
from indexacao.repositorio_duckdb import ResultadoBuscaOuro


def _trecho_exemplo() -> ResultadoBuscaOuro:
    return ResultadoBuscaOuro(
        chunk_id="servicos__ru__p_001",
        contexto="servicos",
        slug="restaurante-universitario",
        tipo_conteudo="pagina_html",
        titulo="Restaurante Universitário",
        secao="Horários",
        campus="itajuba",
        texto="Almoço das 11h30 às 13h30.",
        url_fonte="https://prg.unifei.edu.br/restaurante-universitario/",
        links_referenciados=["https://prape.unifei.edu.br/ru/itajuba/"],
        score=0.92,
    )


def test_formatar_contexto_trechos_vazio_e_com_links() -> None:
    assert "Nenhum trecho oficial" in formatar_contexto_trechos([])

    formatado = formatar_contexto_trechos([_trecho_exemplo()])
    assert "[Trecho 1] (servicos | campus=Itajubá) Restaurante Universitário — Horários" in formatado
    assert "https://prg.unifei.edu.br/restaurante-universitario/" in formatado
    assert "https://prape.unifei.edu.br/ru/itajuba/" in formatado


def test_montar_mensagens_rag_inclui_system_historico_e_pergunta() -> None:
    historico = [{"role": "user", "content": "Qual o horário do RU?"}, {"role": "assistant", "content": "11h30 às 13h30."}]
    msgs = montar_mensagens_rag("E em Itabira?", [_trecho_exemplo()], historico=historico)
    assert msgs[0]["role"] == "system"
    assert "Universidade Federal de Itajubá" in msgs[0]["content"]
    assert msgs[1:3] == historico
    assert msgs[-1]["role"] == "user"
    assert "Pergunta do aluno: E em Itabira?" in msgs[-1]["content"]
