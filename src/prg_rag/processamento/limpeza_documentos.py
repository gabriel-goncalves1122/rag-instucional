from collections import Counter
import re

MAPA_TITULOS_CONHECIDOS: dict[str, str] = {
    "rbo6ji0xalanpmq": "Norma Disciplinar do Corpo Discente",
    "shc72wsjba1zk1u": "Norma de Heteroidentificação da UNIFEI",
    "s2de1ewr00tdkhn": "Norma dos Processos Seletivos",
    "sd07ztwmm7f8xed": "Norma de Regulamentação de Monitoria",
    "69edfwut8deej7v": "Candidato/Vaga e Nota de Corte 2026",
    "dxnrffheumrtldoq": "Candidato/Vaga e Nota de Corte 2025",
    "9qapm8ouhmeiuyz": "Candidato/Vaga e Nota de Corte 2024",
    "srr4shar8wiydxj": "Candidato/Vaga e Nota de Corte 2023",
    "ik2snrskwzpu7oh": "Política de Acompanhamento do Egresso",
}

_PADROES_LIXO = (
    "sign in\nto continue to google drive",
    "sign in to continue to google drive",
    "fazer login para continuar",
)


def resolver_titulo_documento(slug: str) -> str:
    """Resolve um título legível para o documento a partir do slug ou token conhecido."""
    chave = slug.lower().strip()
    if chave in MAPA_TITULOS_CONHECIDOS:
        return MAPA_TITULOS_CONHECIDOS[chave]
    return slug.replace("-", " ").replace("_", " ").title()


def eh_conteudo_valido(texto: str, min_chars: int = 80, max_proporcao_digitos: float = 0.45) -> bool:
    """Verifica se o chunk tem tamanho útil, não é tela de login e não é tabela numérica pura."""
    limpo = texto.strip()
    if len(limpo) < min_chars:
        return False
    lower = limpo.lower()
    if any(padrao in lower for padrao in _PADROES_LIXO):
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


def limpar_texto_documento(texto: str) -> str:
    """Corrige hifenização de quebra de linha e normaliza espaços em textos extraídos."""
    sem_hifen = re.sub(r"(\w)-\n(\w)", r"\1\2", texto)
    linhas = [re.sub(r"[ \t]+", " ", linha).strip() for linha in sem_hifen.splitlines()]
    linhas_limpas = [linha for linha in linhas if linha]
    return "\n".join(linhas_limpas)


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
