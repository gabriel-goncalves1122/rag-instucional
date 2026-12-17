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


_TERMOS_FORMULARIO = ("modelo-", "termo-de-compromisso", "requerimento", "formulario")


def inferir_prioridade_fonte(contexto: str, tipo_conteudo: str, slug: str = "") -> float:
    """Define peso de ranking para priorizar FAQs, páginas e calendários sobre formulários e decisões pontuais."""
    slug_lower = slug.lower()
    if any(t in slug_lower for t in _TERMOS_FORMULARIO) and contexto != "servicos":
        return 0.70
    if tipo_conteudo == "faq_qa":
        return 1.35
    if contexto in {"cops", "servicos", "institucional", "cursos_individuais", "tutoriais"} and tipo_conteudo in {
        "pagina_html",
        "tutorial_ocr",
    }:
        return 1.25
    if contexto == "institucional_arquivos":
        return 0.95 if slug_lower.startswith("decisao-") else 1.25
    if contexto == "documentos_arquivos":
        return 1.05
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


def _converter_tabelas_para_markdown(raiz: Tag) -> None:
    """Converte elementos <table> em linhas Markdown estruturadas antes da extração de texto."""
    for tabela in raiz.find_all("table"):
        linhas_md: list[str] = []
        for idx_tr, tr in enumerate(tabela.find_all("tr")):
            celulas = [
                re.sub(r"\s+", " ", td.get_text(" ", strip=True)).replace("|", "/")
                for td in tr.find_all(["th", "td"])
            ]
            if not any(celulas):
                continue
            linhas_md.append("| " + " | ".join(celulas) + " |")
            if idx_tr == 0:
                linhas_md.append("| " + " | ".join("---" for _ in celulas) + " |")
        if linhas_md:
            tabela.replace_with("\n" + "\n".join(linhas_md) + "\n")
        else:
            tabela.decompose()


def _marcar_cabecalhos_markdown(raiz: Tag) -> None:
    """Preserva hierarquia de títulos HTML (h1..h4) como cabeçalhos Markdown."""
    niveis = {"h1": "#", "h2": "##", "h3": "###", "h4": "####"}
    for tag_nome, prefixo in niveis.items():
        for cab in raiz.find_all(tag_nome):
            texto_cab = re.sub(r"\s+", " ", cab.get_text(" ", strip=True))
            if texto_cab and not texto_cab.startswith("#"):
                cab.string = f"\n{prefixo} {texto_cab}\n"


def extrair_texto_principal(html_ou_soup: BeautifulSoup | str) -> tuple[str, list[str]]:
    """Isola conteúdo principal, preserva tabelas/cabeçalhos em Markdown e links úteis inline."""
    soup = _como_soup(html_ou_soup)
    raiz = (
        soup.select_one(".entry-content")
        or soup.find("main")
        or soup.find("article")
        or soup.select_one("#content")
        or soup.body
    )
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
    _converter_tabelas_para_markdown(raiz)
    _marcar_cabecalhos_markdown(raiz)
    texto = _normalizar_espacos(raiz.get_text("\n", strip=True))
    return texto, links


def segmentar_texto(texto: str, max_chars: int = 700, overlap: int = 100) -> list[str]:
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


_RE_HEADING_MD = re.compile(r"^(#{1,4})\s+(.+)$")
_RE_CTA_ISOLADO = re.compile(r"^(?:clique aqui|acesse aqui|saiba mais|leia mais)\.?$", re.I)


def _eh_apenas_heading(bloco: str) -> bool:
    linhas = [l.strip() for l in bloco.splitlines() if l.strip()]
    return bool(linhas) and all(_RE_HEADING_MD.match(l) for l in linhas)


def segmentar_por_secoes(
    texto: str,
    max_chars: int = 700,
    overlap: int = 100,
    secao_padrao: str = "Conteúdo Geral",
) -> list[tuple[str, str]]:
    """Segmenta texto Markdown por cabeçalhos, injetando o contexto da seção em cada chunk."""
    texto_limpo = texto.strip()
    if not texto_limpo:
        return []

    blocos: list[tuple[str, str]] = []
    secao_atual = secao_padrao
    linhas_atuais: list[str] = []

    for linha in texto_limpo.splitlines():
        l_strip = linha.strip()
        if _RE_CTA_ISOLADO.match(l_strip):
            continue
        if m := _RE_HEADING_MD.match(l_strip):
            corpo = "\n".join(linhas_atuais).strip()
            if corpo:
                blocos.append((secao_atual, corpo))
                linhas_atuais = []
            secao_atual = m.group(2).strip("* ").strip() or secao_atual
            linhas_atuais.append(linha)
        else:
            linhas_atuais.append(linha)

    corpo_final = "\n".join(linhas_atuais).strip()
    if corpo_final:
        blocos.append((secao_atual, corpo_final))

    # Agrupa blocos consecutivos pequenos até o limite max_chars antes de fatiar os longos
    resultado: list[tuple[str, str]] = []
    buffer_secao = ""
    buffer_textos: list[str] = []

    def _descarregar_buffer() -> None:
        if not buffer_textos:
            return
        combinado = "\n\n".join(buffer_textos).strip()
        if _eh_apenas_heading(combinado):
            return
        if len(combinado) <= max_chars:
            resultado.append((buffer_secao or secao_padrao, combinado))
            return
        prefixo = f"[{buffer_secao}]\n" if buffer_secao and buffer_secao != secao_padrao else ""
        limite_corpo = max(300, max_chars - len(prefixo))
        for parte in segmentar_texto(combinado, max_chars=limite_corpo, overlap=overlap):
            if _eh_apenas_heading(parte):
                continue
            conteudo = f"{prefixo}{parte}" if prefixo and not parte.startswith(f"[{buffer_secao}]") and not parte.startswith("#") else parte
            resultado.append((buffer_secao or secao_padrao, conteudo))

    for sec, corpo in blocos:
        if _eh_apenas_heading(corpo):
            continue
        tamanho_atual = sum(len(t) + 2 for t in buffer_textos)
        if buffer_textos and tamanho_atual + len(corpo) > max_chars:
            _descarregar_buffer()
            buffer_textos = []
            buffer_secao = sec
        if not buffer_textos:
            buffer_secao = sec
        buffer_textos.append(corpo)

    _descarregar_buffer()
    return resultado
