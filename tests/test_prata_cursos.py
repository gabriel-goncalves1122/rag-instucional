from processamento.prata_cursos import extrair_curso_estruturado


def test_extrair_curso_estruturado() -> None:
    html = """
    <html>
      <head><title>Engenharia de Computação – PRG</title></head>
      <body>
        <div class="entry-content">
          <p>Unidade Acadêmica Responsável</p>
          <p>Instituto de Engenharia de Sistemas e Tecnologia da Informação – IESTI</p>
          <p>Coordenador</p>
          <p>Prof. Dr. Edvard Martins de Oliveira</p>
          <p>Duração padrão</p>
          <p>10 semestres</p>
          <p>Turno</p>
          <p>Integral</p>
          <p>E-mail</p>
          <p>eco.itajuba@unifei.edu.br</p>
          <a href="https://sigaa.unifei.edu.br/sigaa/public/curso/portal.jsf?id=123">PPC</a>
          <a href="https://emec.mec.gov.br/emec/consulta-cadastro">e-MEC</a>
        </div>
      </body>
    </html>
    """
    curso = extrair_curso_estruturado(
        html,
        slug="engenharia-de-computacao",
        url_curso="https://prg.unifei.edu.br/cursos/engenharia-de-computacao/",
    )
    assert curso.nome == "Engenharia de Computação"
    assert curso.campus == "itajuba"
    assert curso.duracao == "10 semestres"
    assert curso.turno == "Integral"
    assert curso.email == "eco.itajuba@unifei.edu.br"
    assert "sigaa.unifei.edu.br" in curso.url_ppc_sigaa
    assert "emec.mec.gov.br" in curso.url_emec
