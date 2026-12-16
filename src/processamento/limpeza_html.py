import re
from bs4 import BeautifulSoup, Tag


def _normalizar_espacos(texto: str) -> str:
    linhas = [re.sub(r"[ \t]+", " ", linha).strip() for linha in texto.splitlines()]
    linhas_limpas = [linha for linha in linhas if linha]
    return "\n".join(linhas_limpas)


def inferir_campus(slug: str, titulo: str = "", contexto: str = "") -> str:
    """Infere o campus a partir do slug/título (itajuba, itabira, pouso_alegre, ead, semipresencial ou geral)."""
    texto = f"{slug} {titulo}".lower()
    if "itabira" in texto or "caai" in texto or "crai" in texto or "deg" == slug.lower():
        return "itabira"
    if "pouso-alegre" in texto or "pouso alegre" in texto:
        return "pouso_alegre"
    if "semipresencial" in texto:
        return "semipresencial"
    if "ead" in texto or "distancia" in texto:
        return "ead"
    if "itajuba" in texto or contexto == "cursos_individuais" or slug in {"cra", "cpaa", "cceae"}:
        return "itajuba"
    return "geral"


def inferir_prioridade_fonte(contexto: str, tipo_conteudo: str) -> float:
    """Define peso de ranking para priorizar FAQs e páginas explicativas sobre PDFs longos."""
    if tipo_conteudo == "faq_qa":
        return 1.25
    if contexto in {"cops", "servicos", "institucional", "cursos_individuais", "tutoriais"} and tipo_conteudo in {
        "pagina_html",
        "tutorial_ocr",
    }:
        return 1.20
    if contexto == "documentos_arquivos":
        return 1.10
    return 1.0


def _como_soup(html_ou_soup: BeautifulSoup | str) -> BeautifulSoup:
    return BeautifulSoup(html_ou_soup, "lxml") if isinstance(html_ou_soup, str) else html_ou_soup


def extrair_titulo_pagina(html_ou_soup: BeautifulSoup | str) -> str:
    """Extrai o título limpo da página HTML removendo o sufixo padrão do site."""
    soup = _como_soup(html_ou_soup)
    if soup.title and soup.title.string:
        titulo = re.sub(r"\s*[–-]\s*PRG\s*$", "", soup.title.string.strip())
        return titulo.strip() or "Sem título"
    h1 = soup.find("h1")
    return h1.get_text(" ", strip=True) if h1 else "Sem título"


def _extrair_links(elemento: Tag) -> list[str]:
    links: list[str] = []
    for a in elemento.find_all("a", href=True):
        href = str(a["href"]).strip()
        if href.startswith("http") and href not in links:
            links.append(href)
    return links


def _embutir_links_markdown(elemento: Tag) -> None:
    """Converte tags <a> com URL externa em [texto](url) inline antes da extração de texto."""
    for a in elemento.find_all("a", href=True):
        href = str(a["href"]).strip()
        texto_link = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
        if href.startswith("http") and texto_link and href not in texto_link:
            a.replace_with(f"[{texto_link}]({href})")


def extrair_acordeoes_elementor(html_ou_soup: BeautifulSoup | str) -> list[tuple[str, str, list[str]]]:
    """Extrai pares (pergunta, resposta, links) de widgets .elementor-accordion-item."""
    soup = _como_soup(html_ou_soup)
    itens: list[tuple[str, str, list[str]]] = []

    for bloco in soup.select(".elementor-accordion-item"):
        titulo_el = bloco.select_one(".elementor-accordion-title")
        conteudo_el = bloco.select_one(".elementor-tab-content")
        if titulo_el is None or conteudo_el is None:
            continue

        links = _extrair_links(conteudo_el)
        _embutir_links_markdown(conteudo_el)
        pergunta = _normalizar_espacos(titulo_el.get_text(" ", strip=True))
        resposta = _normalizar_espacos(conteudo_el.get_text("\n", strip=True))
        if pergunta and resposta:
            itens.append((pergunta, resposta, links))

    return itens


def extrair_texto_principal(html_ou_soup: BeautifulSoup | str) -> tuple[str, list[str]]:
    """Isola .entry-content/<main>, remove menus/ruído e preserva links úteis inline."""
    soup = _como_soup(html_ou_soup)
    raiz = soup.select_one(".entry-content") or soup.find("main") or soup.body
    if raiz is None:
        return "", []

    for tag_ruido in raiz.select(
        "script, style, noscript, nav, header, footer, form, svg, "
        ".skip-link, .screen-reader-text, .elementor-nav-menu, .ast-mobile-header-wrap, "
        ".ast-breadcrumbs, .elementor-widget-eael-simple-menu, .eael-simple-menu-container, "
        ".elementor-widget-theme-site-logo"
    ):
        tag_ruido.decompose()

    links = _extrair_links(raiz)
    _embutir_links_markdown(raiz)
    texto = _normalizar_espacos(raiz.get_text("\n", strip=True))
    return texto, links


def segmentar_texto(texto: str, max_chars: int = 1200, overlap: int = 150) -> list[str]:
    """Segmenta texto longo em blocos respeitando quebras de linha e sobreposição."""
    texto_limpo = texto.strip()
    if not texto_limpo:
        return []
    if len(texto_limpo) <= max_chars:
        return [texto_limpo]

    chunks: list[str] = []
    inicio = 0
    tamanho = len(texto_limpo)

    while inicio < tamanho:
        fim = min(inicio + max_chars, tamanho)
        if fim < tamanho:
            quebra = texto_limpo.rfind("\n", inicio, fim)
            if quebra > inicio + max_chars // 2:
                fim = quebra
        trecho = texto_limpo[inicio:fim].strip()
        if trecho:
            chunks.append(trecho)
        if fim >= tamanho:
            break
        inicio = max(fim - overlap, inicio + 1)

    return chunks
