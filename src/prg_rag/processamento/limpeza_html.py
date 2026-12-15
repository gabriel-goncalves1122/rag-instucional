import re
from bs4 import BeautifulSoup, Tag

_RE_ESPACOS = re.compile(r"[ \t]+")
_RE_SUFIXO_TITULO = re.compile(r"\s*[–-]\s*PRG\s*$")


def _como_soup(html_ou_soup: str | BeautifulSoup) -> BeautifulSoup:
    return html_ou_soup if isinstance(html_ou_soup, BeautifulSoup) else BeautifulSoup(html_ou_soup, "lxml")


def _normalizar_espacos(texto: str) -> str:
    linhas = [_RE_ESPACOS.sub(" ", linha).strip() for linha in texto.splitlines()]
    linhas_limpas = [linha for linha in linhas if linha]
    return "\n".join(linhas_limpas)


def extrair_titulo_pagina(html: str | BeautifulSoup) -> str:
    """Extrai o título limpo da página HTML removendo o sufixo padrão do site."""
    soup = _como_soup(html)
    if soup.title and soup.title.string:
        titulo = _RE_SUFIXO_TITULO.sub("", soup.title.string.strip())
        return titulo.strip() or "Sem título"
    h1 = soup.find("h1")
    return h1.get_text(" ", strip=True) if h1 else "Sem título"


def _extrair_links(elemento: Tag) -> list[str]:
    links: list[str] = []
    vistos: set[str] = set()
    for a in elemento.find_all("a", href=True):
        href = str(a["href"]).strip()
        if href.startswith("http") and href not in vistos:
            vistos.add(href)
            links.append(href)
    return links


def extrair_acordeoes_elementor(html: str | BeautifulSoup) -> list[tuple[str, str, list[str]]]:
    """Extrai pares (pergunta, resposta, links) de widgets .elementor-accordion-item."""
    soup = _como_soup(html)
    itens: list[tuple[str, str, list[str]]] = []

    for bloco in soup.select(".elementor-accordion-item"):
        titulo_el = bloco.select_one(".elementor-accordion-title")
        conteudo_el = bloco.select_one(".elementor-tab-content")
        if titulo_el is None or conteudo_el is None:
            continue

        pergunta = _normalizar_espacos(titulo_el.get_text(" ", strip=True))
        resposta = _normalizar_espacos(conteudo_el.get_text("\n", strip=True))
        if pergunta and resposta:
            itens.append((pergunta, resposta, _extrair_links(conteudo_el)))

    return itens


def extrair_texto_principal(html: str | BeautifulSoup) -> tuple[str, list[str]]:
    """Isola o conteúdo principal (.entry-content ou <main>) removendo ruído de layout."""
    soup = _como_soup(html)
    raiz = soup.select_one(".entry-content") or soup.find("main") or soup.body
    if raiz is None:
        return "", []

    for tag_ruido in raiz.select(
        "script, style, noscript, nav, header, footer, form, svg, "
        ".skip-link, .screen-reader-text, .elementor-nav-menu, .ast-mobile-header-wrap, .ast-breadcrumbs"
    ):
        tag_ruido.decompose()

    links = _extrair_links(raiz)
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
