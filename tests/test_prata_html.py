from pathlib import Path

from core.modelos import MetadadosBronze
from ingestao.comum.escritor_bronze import salvar_proveniencia
from processamento.limpeza_html import segmentar_por_secoes
from processamento.prata_html import processar_faqs_para_prata, processar_paginas_para_prata


def test_segmentar_por_secoes_elimina_cabecalhos_orfaos_e_ctas() -> None:
    md = (
        "# Título Órfão\n\n"
        "# Seção Real\n"
        "O aluno deve solicitar o ajuste de matrícula pelo SIGAA dentro do prazo previsto no calendário.\n"
        "Clique aqui\n\n"
        "# Cabeçalho Final Sem Corpo"
    )
    secoes = segmentar_por_secoes(md, max_chars=700, secao_padrao="Página")
    assert len(secoes) == 1
    sec, texto = secoes[0]
    assert "SIGAA" in texto
    assert "Clique aqui" not in texto
    assert not texto.strip().endswith("# Cabeçalho Final Sem Corpo")


def test_processar_faqs_e_paginas_para_prata(tmp_path: Path) -> None:
    bronze = tmp_path / "bronze"
    prata = tmp_path / "prata"
    (bronze / "faqs").mkdir(parents=True)
    (bronze / "servicos").mkdir(parents=True)

    faq_html = bronze / "faqs" / "faq_teste.html"
    faq_html.write_text(
        """
        <html><head><title>FAQ Teste – PRG</title></head><body>
        <div class="elementor-accordion-item">
          <div class="elementor-accordion-title">Como faço matrícula?</div>
          <div class="elementor-tab-content">Pelo <a href="https://sigaa.unifei.edu.br">SIGAA</a>.</div>
        </div>
        </body></html>
        """,
        encoding="utf-8",
    )
    salvar_proveniencia(
        bronze / "faqs" / "faqs__proveniencia.json",
        [
            MetadadosBronze(
                contexto="faqs",
                slug="faq-teste",
                url="https://prg.unifei.edu.br/faq-teste/",
                caminho_html=str(faq_html),
                status_code=200,
                tamanho_bytes=100,
                sha256="a" * 64,
                coletado_em_utc="2026-01-01T00:00:00Z",
            )
        ],
    )

    pag_html = bronze / "servicos" / "ru.html"
    pag_html.write_text(
        """
        <html><head><title>RU – PRG</title></head><body>
        <main><h1>Restaurante Universitário</h1>
        <p>O Restaurante Universitário atende os campi de Itajubá e Itabira no almoço e jantar.</p>
        </main></body></html>
        """,
        encoding="utf-8",
    )
    salvar_proveniencia(
        bronze / "servicos" / "servicos__proveniencia.json",
        [
            MetadadosBronze(
                contexto="servicos",
                slug="restaurante-universitario",
                url="https://prg.unifei.edu.br/restaurante-universitario/",
                caminho_html=str(pag_html),
                status_code=200,
                tamanho_bytes=100,
                sha256="b" * 64,
                coletado_em_utc="2026-01-01T00:00:00Z",
            )
        ],
    )

    chunks_faq = processar_faqs_para_prata(bronze, prata)
    chunks_pag = processar_paginas_para_prata(bronze, prata)

    assert len(chunks_faq) == 1
    assert chunks_faq[0].tipo_conteudo == "faq_qa"
    assert "https://sigaa.unifei.edu.br" in chunks_faq[0].links_referenciados
    assert len(chunks_pag) == 1
    assert chunks_pag[0].tipo_conteudo == "pagina_html"
    assert "Itajubá e Itabira" in chunks_pag[0].texto
