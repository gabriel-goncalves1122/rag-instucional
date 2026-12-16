import re
import unicodedata

from indexacao.repositorio_duckdb import ResultadoBuscaOuro

_SINONIMOS: dict[str, str] = {
    "bandejao": "restaurante universitário RU",
    "ru": "restaurante universitário RU",
    "trancar": "suspensão programa graduação trancamento",
    "trancamento": "suspensão programa graduação trancamento",
    "ajuste": "ajuste matrícula disciplinas cpaa",
    "estagio": "estágio termo compromisso TCE cceae",
    "bolsa": "bolsas permanência assistência estudantil",
    "auxilio": "auxílio permanência assistência estudantil",
    "moradia": "moradia estudantil residência",
    "alojamento": "moradia estudantil residência",
    "trote": "trote norma disciplinar proibição",
}


def _normalizar_tokens(texto: str) -> set[str]:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return set(re.findall(r"[a-z0-9]+", sem_acento.lower()))


def detectar_campus_na_consulta(consulta: str) -> str | None:
    """Detecta menção explícita a um campus ou modalidade na pergunta."""
    sem_acento = unicodedata.normalize("NFKD", consulta).encode("ascii", "ignore").decode("ascii").lower()
    if "itajuba" in sem_acento:
        return "itajuba"
    if "itabira" in sem_acento:
        return "itabira"
    if "pouso alegre" in sem_acento:
        return "pouso_alegre"
    if "semipresencial" in sem_acento:
        return "semipresencial"
    if "ead" in sem_acento or "distancia" in sem_acento:
        return "ead"
    return None


_TEMAS_AUTONOMOS = {
    "sigaa", "sisu", "vestibular", "seriado", "eduroam", "ru",
    "restaurante", "moradia", "trote", "estagio", "trancamento", "matricula",
}
_MARCADORES_DEPENDENCIA = (
    "e ", "qual ", "quais ", "essa ", "esse ", "isso ", "dele", "dela",
    "como funciona", "como me ", "onde ",
)


def contextualizar_consulta(
    pergunta: str,
    historico: list[dict[str, str]] | None = None,
) -> str:
    """Anexa histórico apenas quando a pergunta é dependente e não inicia um novo tema."""
    limpa = pergunta.strip()
    if not historico:
        return limpa

    tokens = _normalizar_tokens(limpa)
    if tokens & _TEMAS_AUTONOMOS:
        return limpa

    lower = limpa.lower()
    eh_dependente = len(limpa.split()) <= 5 or any(lower.startswith(m) or f" {m}" in lower for m in _MARCADORES_DEPENDENCIA)
    if not eh_dependente:
        return limpa

    ultimas_usuario = [
        m["content"].strip()
        for m in historico
        if m.get("role") == "user" and m.get("content", "").strip()
    ]
    if not ultimas_usuario:
        return limpa

    contexto_perguntas = " ".join(ultimas_usuario[-2:])
    return f"{contexto_perguntas} — {limpa}"


def expandir_consulta(consulta: str) -> str:
    """Adiciona termos institucionais equivalentes a gírias/sinônimos comuns na consulta."""
    tokens = _normalizar_tokens(consulta)
    extras: list[str] = []
    for chave, expansao in _SINONIMOS.items():
        if chave in tokens and expansao not in extras:
            extras.append(expansao)
    if not extras:
        return consulta
    return f"{consulta} ({' '.join(extras)})"


def _familia_titulo(titulo: str) -> str:
    """Agrupa títulos repetitivos de editais (ex.: 'Edital No 53 2025' -> 'edital-unifei')."""
    norm = re.sub(r"\d+", "", titulo.lower())
    return re.sub(r"\s+", " ", norm).strip()


def selecionar_trechos_diversos(
    trechos: list[ResultadoBuscaOuro],
    limite: int = 3,
) -> list[ResultadoBuscaOuro]:
    """Seleciona até `limite` trechos priorizando URLs e famílias de título distintas."""
    if len(trechos) <= limite:
        return trechos

    selecionados: list[ResultadoBuscaOuro] = []
    urls_vistas: set[str] = set()
    familias_vistas: set[str] = set()
    urls_novas_mesma_familia: list[ResultadoBuscaOuro] = []
    restantes: list[ResultadoBuscaOuro] = []

    for trecho in trechos:
        familia = _familia_titulo(trecho.titulo)
        if trecho.url_fonte not in urls_vistas and familia not in familias_vistas:
            selecionados.append(trecho)
            urls_vistas.add(trecho.url_fonte)
            familias_vistas.add(familia)
            if len(selecionados) == limite:
                return selecionados
        elif trecho.url_fonte not in urls_vistas:
            urls_novas_mesma_familia.append(trecho)
            urls_vistas.add(trecho.url_fonte)
        else:
            restantes.append(trecho)

    for trecho in [*urls_novas_mesma_familia, *restantes]:
        selecionados.append(trecho)
        if len(selecionados) == limite:
            break
    return selecionados
