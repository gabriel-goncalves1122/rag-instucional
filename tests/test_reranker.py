from indexacao.repositorio_duckdb import ResultadoBuscaOuro
from indexacao.reranker import reordenar_por_reranker


def _cand(cid: str, titulo: str, texto: str, score: float) -> ResultadoBuscaOuro:
    return ResultadoBuscaOuro(
        chunk_id=cid,
        contexto="cursos_individuais",
        slug=cid,
        tipo_conteudo="pagina_html",
        titulo=titulo,
        secao="Geral",
        campus="itajuba",
        texto=texto,
        url_fonte=f"https://prg.unifei.edu.br/{cid}/",
        score=score,
    )


def test_reordenar_por_reranker_inverte_ranking_com_pontuador_fake() -> None:
    candidatos = [
        _cand("email", "Acesso ao E-mail", "Configuração de e-mail institucional", 0.90),
        _cand("cco", "Ciência da Computação", "Coordenação do curso: cco@unifei.edu.br", 0.70),
        _cand("adm", "Administração", "Curso de Administração em Itajubá", 0.60),
    ]

    def pontuador_fake(consulta: str, docs: list[str]) -> list[float]:
        assert "Ciência da Computação" in consulta
        return [-3.0, 4.5, -5.0]

    reordenados = reordenar_por_reranker("E-mail da coordenação de Ciência da Computação", candidatos, top_k=2, pontuador=pontuador_fake)
    assert [r.chunk_id for r in reordenados] == ["cco", "email"]
    assert reordenados[0].titulo == "Ciência da Computação"


def test_reordenar_por_reranker_lista_vazia_e_unico() -> None:
    assert reordenar_por_reranker("teste", [], top_k=5) == []
    unico = [_cand("u1", "Título", "Texto", 0.5)]
    assert reordenar_por_reranker("teste", unico, top_k=5) == unico
