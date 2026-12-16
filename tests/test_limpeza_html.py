from bs4 import BeautifulSoup

from processamento.limpeza_html import (
    extrair_acordeoes_elementor,
    extrair_texto_principal,
    extrair_titulo_pagina,
    segmentar_texto,
)


def test_extrair_titulo_pagina_remove_sufixo_prg() -> None:
    html = "<html><head><title>FAQ – INGRESSANTES – PRG</title></head><body></body></html>"
    assert extrair_titulo_pagina(html) == "FAQ – INGRESSANTES"


def test_extrair_acordeoes_elementor() -> None:
    html = """
    <div class="elementor-accordion-item">
      <div class="elementor-accordion-title">Existe trote na UNIFEI?</div>
      <div class="elementor-tab-content">
        Não, o trote é proibido. Veja a <a href="https://prg.unifei.edu.br/norma">Norma</a>.
      </div>
    </div>
    """
    itens = extrair_acordeoes_elementor(html)
    assert len(itens) == 1
    pergunta, resposta, links = itens[0]
    assert pergunta == "Existe trote na UNIFEI?"
    assert "trote é proibido" in resposta
    assert links == ["https://prg.unifei.edu.br/norma"]


def test_extrair_texto_principal_remove_ruido() -> None:
    html = """
    <html><body>
      <header>Menu</header>
      <div class="entry-content">
        <script>console.log('x')</script>
        <h1>Ciência da Computação</h1>
        <p>Duração: 4 anos.</p>
      </div>
      <footer>Rodapé</footer>
    </body></html>
    """
    texto, _ = extrair_texto_principal(html)
    assert "Ciência da Computação" in texto
    assert "Duração: 4 anos." in texto
    assert "Menu" not in texto
    assert "Rodapé" not in texto
    assert "console.log" not in texto


def test_extrair_texto_principal_remove_eael_menu_e_embute_links() -> None:
    html = """
    <div class="entry-content">
      <div class="elementor-widget-eael-simple-menu">Início Cursos Seriado</div>
      <p>Veja o <a href="https://sigaa.unifei.edu.br/ppc">Projeto Pedagógico</a>.</p>
    </div>
    """
    texto, links = extrair_texto_principal(BeautifulSoup(html, "lxml"))
    assert "Início Cursos Seriado" not in texto
    assert "[Projeto Pedagógico](https://sigaa.unifei.edu.br/ppc)" in texto
    assert links == ["https://sigaa.unifei.edu.br/ppc"]


def test_segmentar_texto_respeita_tamanho() -> None:
    texto = "\n".join([f"Linha {i} com conteúdo de exemplo." for i in range(40)])
    chunks = segmentar_texto(texto, max_chars=250, overlap=40)
    assert len(chunks) > 1
    assert all(len(c) <= 250 for c in chunks)
