from collections import Counter
import re

from processamento.limpeza_html import segmentar_texto

MAPA_TITULOS_CONHECIDOS: dict[str, str] = {
    "rbo6ji0xalanpmq": "Norma Disciplinar do Corpo Discente",
    "shc72wsjba1zk1u": "Norma de Heteroidentificação da UNIFEI",
    "s2de1ewr00tdkhn": "Norma dos Processos Seletivos",
    "sd07ztwmm7f8xed": "Norma de Regulamentação de Monitoria",
    "69edfwut8deej7v": "Candidato/Vaga e Nota de Corte 2026",
    "dxnrfheumrtldoq": "Candidato/Vaga e Nota de Corte 2025",
    "9qapm8ouhmeiuyz": "Candidato/Vaga e Nota de Corte 2024",
    "srr4shar8wiydxj": "Candidato/Vaga e Nota de Corte 2023",
    "ik2snrskwzpu7oh": "Política de Acompanhamento do Egresso",
    "resolucao-cepead-no-17-de-29-de-dezembro-de-2025": "Norma de Graduação da UNIFEI (Resolução CEPEAd nº 17/2025)",
    "resolucao-cepead-no17-de-29-de-dezembro-de-2025": "Norma de Graduação da UNIFEI (Resolução CEPEAd nº 17/2025)",
    "norma-de-graduacao": "Norma de Graduação da UNIFEI (Resolução CEPEAd nº 17/2025)",
    "resolucao-cepead-no-66-2020-de-16-de-junho-de-2020": "Norma para Curricularização da Extensão (Resolução CEPEAd nº 66/2020)",
}

_PADROES_LIXO = (
    "sign in\nto continue to google drive",
    "sign in to continue to google drive",
    "fazer login para continuar",
)


_RE_SLUG_GENERICO = re.compile(r"^(?:acesse|clique|edit|saiba-mais|instrucao-normativa)(?:-[0-9a-f]{6})?$|-[0-9a-f]{6}$")
_RE_LINHA_NAO_TITULO = re.compile(r"^(?:https?://|\d{2}/\d{2}/\d{4}|minist[eé]rio da educa|universidade federal|pr[oó]-reitoria|\||---)", re.I)
_RE_ATO_NORMATIVO = re.compile(r"^(?:INSTRU[ÇC][ÃA]O NORMATIVA|RESOLU[ÇC][ÃA]O)\b", re.I)
_RE_INICIO_EMENTA = re.compile(r"^(?:Estabelece|Disp[õo]e|Regulamenta|Institui|Altera|Aprova)\b", re.I)


def _limpar_cabecalho_titulo(texto: str) -> str:
    limpa = re.sub(r"[#*[\]]+", "", texto).strip()
    limpa = re.sub(r"^Universidade Federal de Itajub[aá]\s+", "", limpa, flags=re.I)
    return re.sub(r"\s+", " ", limpa).strip()


def _extrair_titulo_de_amostra(texto_amostra: str) -> str | None:
    linhas = [re.sub(r"[#*]+", "", l).strip() for l in texto_amostra.splitlines() if l.strip()]
    for idx, linha in enumerate(linhas[:12]):
        if _RE_ATO_NORMATIVO.match(linha):
            ato = re.sub(r",\s*$", "", linha)
            ementa_partes: list[str] = []
            for seg in linhas[idx + 1 : idx + 25]:
                if re.match(r"^(?:O\s+PR[ÓO]-REITOR|CAP[ÍI]TULO|Art\.|CONSIDERANDO)\b", seg, re.I):
                    break
                if re.match(r"^(?:DE\s+\d|20\d{2}$)", seg, re.I) and not ementa_partes:
                    continue
                if ementa_partes or _RE_INICIO_EMENTA.match(seg):
                    ementa_partes.append(seg)
                    if seg.endswith(".") or len(" ".join(ementa_partes)) >= 120:
                        break
            if ementa_partes:
                ementa = re.sub(r"\s+", " ", " ".join(ementa_partes)).strip()
                return f"{ato} — {ementa[:130].rstrip(' ,;')}"
            return ato

    for linha in linhas[:12]:
        limpa = _limpar_cabecalho_titulo(linha)
        if not (12 <= len(limpa) <= 120):
            continue
        if _RE_LINHA_NAO_TITULO.match(limpa):
            continue
        if sum(c.isalpha() for c in limpa) < 8:
            continue
        return limpa
    return None


def resolver_titulo_documento(slug: str, texto_amostra: str = "") -> str:
    """Resolve um título legível para o documento a partir do slug, token ou cabeçalho extraído."""
    chave = slug.lower().strip()
    if chave in MAPA_TITULOS_CONHECIDOS:
        return MAPA_TITULOS_CONHECIDOS[chave]
    if texto_amostra and _RE_SLUG_GENERICO.search(chave):
        if titulo_extraido := _extrair_titulo_de_amostra(texto_amostra):
            return titulo_extraido
    return slug.replace("-", " ").replace("_", " ").title()


def eh_conteudo_valido(texto: str, min_chars: int = 80, max_proporcao_digitos: float = 0.45) -> bool:
    """Verifica se o chunk tem tamanho útil, não é login, formulário em branco ou tabela numérica pura."""
    limpo = texto.strip()
    if len(limpo) < min_chars:
        return False
    lower = limpo.lower()
    if any(padrao in lower for padrao in _PADROES_LIXO):
        return False
    if limpo.count("____") >= 2 or limpo.count("\u2002\u2002") >= 2 or limpo.count("(  )") >= 3:
        return False
    proporcao_digitos = sum(ch.isdigit() for ch in limpo) / len(limpo)
    return proporcao_digitos <= max_proporcao_digitos


def detectar_formato_por_magic_bytes(cabecalho: bytes, extensao: str = "") -> str:
    """Identifica o formato real do arquivo pelos magic bytes, com fallback na extensão."""
    if cabecalho.startswith(b"%PDF"):
        return "pdf"
    if cabecalho.startswith(b"PK\x03\x04"):
        return "docx"
    if cabecalho.startswith(b"\xd0\xcf\x11\xe0"):
        return "doc_legado"
    if cabecalho.lstrip().lower().startswith((b"<!doctype html", b"<html")):
        return "html"

    ext = extensao.lower().lstrip(".")
    if ext in {"pdf", "docx", "html"}:
        return ext
    return "desconhecido"


_RE_CARIMBO_SIPAC = re.compile(r"^(?:\d{2}/\d{2}/\d{4},\s+\d{2}:\d{2}|.*sipac\.unifei\.edu\.br.*)$", re.I)
_RE_RODAPE_INSTITUCIONAL = re.compile(
    r"^(?:Av\.\s*BPS,\s*1303.*|CEP\s*37\.?500[- ]?903.*|Tel\.?:\s*\(35\)\s*3629.*)$",
    re.I,
)
_RE_SUMARIO_PONTILHADO = re.compile(r"\.{5,}")
_RE_MARCADOR_ESTRUTURAL = re.compile(
    r"^(?:#{1,4}\s|[|\-*•]|(?:CAP[IÍ]TULO|SE[ÇC][ÃA]O|T[IÍ]TULO|ANEXO|Art\.|§)\b|\d+[.)])",
    re.I,
)


def limpar_texto_documento(texto: str) -> str:
    """Remove carimbos SIPAC/rodapés/sumários, junta hifenização e recompõe quebras verticais de PDF."""
    sem_hifen = re.sub(r"(\w)-\n(\w)", r"\1\2", texto)
    linhas_filtradas: list[str] = []
    for raw in sem_hifen.splitlines():
        limpa = re.sub(r"[ \t]+", " ", raw).strip()
        if (
            not limpa
            or _RE_CARIMBO_SIPAC.match(limpa)
            or _RE_RODAPE_INSTITUCIONAL.match(limpa)
            or _RE_SUMARIO_PONTILHADO.search(limpa)
        ):
            continue
        linhas_filtradas.append(limpa)

    recompostas: list[str] = []
    for linha in linhas_filtradas:
        if (
            recompostas
            and not recompostas[-1].endswith((".", ":", ";", "!", "?"))
            and not _RE_MARCADOR_ESTRUTURAL.match(linha)
            and not _RE_MARCADOR_ESTRUTURAL.match(recompostas[-1])
            and (linha[0].islower() or len(recompostas[-1]) < 45)
        ):
            recompostas[-1] = f"{recompostas[-1]} {linha}"
        else:
            recompostas.append(linha)

    return "\n".join(recompostas)


def remover_cabecalhos_rodapes_repetidos(paginas: list[str]) -> list[str]:
    """Remove linhas curtas idênticas que se repetem em mais de 50% das páginas."""
    if len(paginas) < 3:
        return paginas

    contagem_paginas: Counter[str] = Counter()
    for pagina in paginas:
        linhas_unicas = {
            linha.strip()
            for linha in pagina.splitlines()
            if 0 < len(linha.strip()) <= 120
        }
        for linha in linhas_unicas:
            contagem_paginas[linha] += 1

    limiar = len(paginas) * 0.5
    repetidas = {linha for linha, qtd in contagem_paginas.items() if qtd > limiar}
    if not repetidas:
        return paginas

    resultado: list[str] = []
    for pagina in paginas:
        filtradas = [linha for linha in pagina.splitlines() if linha.strip() not in repetidas]
        resultado.append("\n".join(filtradas))
    return resultado


_RE_ANO_VIGENCIA = re.compile(r"\b(20[1-3]\d)\b")
_RE_SECAO_NORMATIVA = re.compile(
    r"^(?:#{1,4}\s+(.+)|(?:CAP[IÍ]TULO|SE[ÇC][ÃA]O|T[IÍ]TULO|ANEXO)\s+[IVXLCDM\dA-Z]+.*)$",
    re.IGNORECASE,
)
_RE_ARTIGO_OU_ITEM = re.compile(
    r"^(?:Art\.\s*\d+[º°o]?\.?|\d+\.\d+(?:\.\d+)?\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇ])",
)


def extrair_ano_vigencia(slug: str, titulo: str, texto: str = "") -> int | None:
    """Extrai o ano de referência/vigência mais provável a partir do slug, título ou início do texto."""
    anos = [int(a) for a in _RE_ANO_VIGENCIA.findall(f"{slug} {titulo} {texto[:400]}")]
    return max(anos) if anos else None


def segmentar_por_estrutura_normativa(
    texto: str,
    max_chars: int = 700,
    overlap: int = 100,
    secao_inicial: str = "Documento",
) -> list[tuple[str, str]]:
    """Segmenta normas, resoluções e editais respeitando capítulos, artigos e itens numerados."""
    texto_limpo = texto.strip()
    if not texto_limpo:
        return []
    if len(texto_limpo) <= max_chars:
        return [(secao_inicial, texto_limpo)]

    unidades: list[tuple[str, str]] = []
    secao_atual = secao_inicial
    bloco_atual: list[str] = []

    for linha in texto_limpo.splitlines():
        l_strip = linha.strip()
        if not l_strip:
            continue
        if m := _RE_SECAO_NORMATIVA.match(l_strip):
            if bloco_atual:
                unidades.append((secao_atual, "\n".join(bloco_atual)))
                bloco_atual = []
            secao_atual = (m.group(1) or l_strip).strip("#* ").strip()[:120]
            bloco_atual.append(l_strip)
        elif _RE_ARTIGO_OU_ITEM.match(l_strip) and bloco_atual:
            unidades.append((secao_atual, "\n".join(bloco_atual)))
            bloco_atual = [l_strip]
        else:
            bloco_atual.append(l_strip)

    if bloco_atual:
        unidades.append((secao_atual, "\n".join(bloco_atual)))

    chunks: list[tuple[str, str]] = []
    sec_buf = secao_inicial
    textos_buf: list[str] = []

    def _flush() -> None:
        if not textos_buf:
            return
        combinado = "\n".join(textos_buf).strip()
        if len(combinado) <= max_chars:
            chunks.append((sec_buf, combinado))
            return
        prefixo = f"[{sec_buf}]\n" if sec_buf and sec_buf != secao_inicial else ""
        limite = max(300, max_chars - len(prefixo))
        for parte in segmentar_texto(combinado, max_chars=limite, overlap=overlap):
            trecho = f"{prefixo}{parte}" if prefixo and not parte.startswith(f"[{sec_buf}]") else parte
            chunks.append((sec_buf, trecho))

    for sec, unidade in unidades:
        tam_buf = sum(len(t) + 1 for t in textos_buf)
        if textos_buf and (tam_buf + len(unidade) > max_chars or (sec != sec_buf and tam_buf >= max_chars // 2)):
            _flush()
            textos_buf = []
            sec_buf = sec
        if not textos_buf:
            sec_buf = sec
        textos_buf.append(unidade)

    _flush()
    return chunks
