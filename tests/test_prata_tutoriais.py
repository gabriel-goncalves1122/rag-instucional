from prg_rag.processamento.prata_tutoriais import extrair_urls_slides_tutorial


def test_extrair_urls_slides_tutorial_filtra_uploads() -> None:
    html = """
    <div class="entry-content">
      <img src="https://prg.unifei.edu.br/wp-content/uploads/2025/01/slide1.png" />
      <img data-src="https://prg.unifei.edu.br/wp-content/uploads/2025/01/slide2.png" />
      <img src="https://prg.unifei.edu.br/wp-content/themes/astra/logo.svg" />
    </div>
    """
    urls = extrair_urls_slides_tutorial(html)
    assert urls == [
        "https://prg.unifei.edu.br/wp-content/uploads/2025/01/slide1.png",
        "https://prg.unifei.edu.br/wp-content/uploads/2025/01/slide2.png",
    ]
