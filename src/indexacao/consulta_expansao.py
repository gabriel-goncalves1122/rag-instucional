import re
import unicodedata

from indexacao.repositorio_duckdb import ResultadoBuscaOuro

_SINONIMOS: dict[str, str] = {
    "bandejao": "restaurante universitário RU",
    "bandeijao": "restaurante universitário RU",
    "ru": "restaurante universitário RU",
    "jubilar": "desligamento jubilamento norma graduação",
    "jubilamento": "desligamento jubilamento norma graduação",
    "faltas": "frequência mínima reprovação faltas graduação",
    "falta": "frequência mínima reprovação faltas graduação",
    "perdi": "2ª via segunda via",
    "remanescentes": "vagas remanescentes transferência portador diploma",
    "extensao": "curricularização extensão 10% carga horária resolução cepead 66",
    "simultanea": "Lei 12.089 matrícula simultânea dois cursos graduação",
    "graduacoes": "Lei 12.089 matrícula simultânea dois cursos graduação",
    "eduroam": "eduroam rede sem fio wi-fi tutorial",
    "wifi": "eduroam rede sem fio wi-fi tutorial",
    "wi-fi": "eduroam rede sem fio wi-fi tutorial",
    "transferencia": "transferência externa interna vagas remanescentes portador diploma",
    "requerimento": "requerimentos formulário solicitação prg",
    "ingresso": "opções ingresso vestibular seriado sisu transferência",
    "licenciatura": "cursos itajubá distância física licenciatura",
    "trancar": "suspensão programa graduação trancamento",
    "tranca": "suspensão programa graduação trancamento",
    "trancamento": "suspensão programa graduação trancamento",
    "enem": "SISU ENEM ingresso notas",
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
def detectar_campi_na_consulta(consulta: str) -> list[str]:
    """Identifica todos os campi citados explicitamente na consulta."""
    sem_acento = unicodedata.normalize("NFKD", consulta).encode("ascii", "ignore").decode("ascii").lower()
    encontrados: list[str] = []
    if "itajuba" in sem_acento:
        encontrados.append("itajuba")
    if "itabira" in sem_acento:
        encontrados.append("itabira")
    if "pouso alegre" in sem_acento:
        encontrados.append("pouso_alegre")
    if "semipresencial" in sem_acento:
        encontrados.append("semipresencial")
    if "ead" in sem_acento or "distancia" in sem_acento:
        encontrados.append("ead")
    return encontrados


def detectar_campus_na_consulta(consulta: str) -> str | None:
    """Retorna o campus único citado na consulta; retorna None em perguntas gerais ou multi-campus."""
    campi = detectar_campi_na_consulta(consulta)
    return campi[0] if len(campi) == 1 else None


_TEMAS_AUTONOMOS = {
    "sigaa", "sisu", "vestibular", "seriado", "eduroam", "ru",
    "restaurante", "moradia", "trote", "estagio", "trancamento", "matricula",
    "domiciliares", "saude", "atestado", "prape", "auxilio", "bolsa",
    "diploma", "colacao", "desligamento",
}
_MARCADORES_TROCA_ASSUNTO = (
    "mudando de assunto",
    "mudando totalmente de assunto",
    "outra duvida",
    "outro assunto",
    "agora sobre",
)
_MARCADORES_DEPENDENCIA = (
    "e se ", "nesse caso", "nessa cota", "nisso", "disso",
    "dele", "dela", "e no outro", "e na outra", "qual o prazo",
    "esse curso", "essa cota", "nesse curso", " lá", " la?",
)


_ANAFORAS_ENTIDADE = (
    "esse curso", "essa cota", "nesse curso", "nisso", "disso",
    "dele", "dela", "e no outro", "e na outra", " lá", " la?",
    "e para ", "e quanto a ", "e no caso de ",
)


def tem_anafora_explicita(pergunta: str) -> bool:
    """Detecta referência direta ao turno anterior, evitando sobrescrever temas autônomos com 'e se'."""
    sem_acento = unicodedata.normalize("NFKD", pergunta).encode("ascii", "ignore").decode("ascii").lower()
    if any(m in sem_acento for m in _ANAFORAS_ENTIDADE):
        return True
    if len(sem_acento.split()) <= 6 and detectar_campi_na_consulta(pergunta):
        return True
    if _normalizar_tokens(pergunta) & _TEMAS_AUTONOMOS:
        return False
    return any(m in sem_acento for m in _MARCADORES_DEPENDENCIA)


def contextualizar_consulta(
    pergunta: str,
    historico: list[dict[str, str]] | None = None,
) -> str:
    """Anexa histórico apenas quando a pergunta é dependente e não inicia um novo tema."""
    limpa = pergunta.strip()
    if not historico:
        return limpa

    sem_acento = unicodedata.normalize("NFKD", limpa).encode("ascii", "ignore").decode("ascii").lower()
    if any(m in sem_acento for m in _MARCADORES_TROCA_ASSUNTO):
        return limpa

    tokens = _normalizar_tokens(limpa)
    if tokens & _TEMAS_AUTONOMOS:
        return limpa

    eh_dependente = len(limpa.split()) <= 5 or any(m in sem_acento for m in _MARCADORES_DEPENDENCIA)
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


def houve_troca_de_assunto_semantica(
    emb_atual: list[float],
    emb_anterior: list[float],
    limiar: float = 0.32,
) -> bool:
    """Detecta troca de assunto via similaridade de cosseno entre embeddings normalizados."""
    if not emb_atual or not emb_anterior or len(emb_atual) != len(emb_anterior):
        return False
    norm_a = sum(x * x for x in emb_atual) ** 0.5
    norm_b = sum(y * y for y in emb_anterior) ** 0.5
    if norm_a == 0.0 or norm_b == 0.0:
        return False
    cosseno = sum(x * y for x, y in zip(emb_atual, emb_anterior, strict=True)) / (norm_a * norm_b)
    return cosseno < limiar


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


_RE_SEPARADOR_COMPOSTO = re.compile(r"(?:,\s*e\s+|\s+e\s+|\s*;\s*|\?\s+)", re.IGNORECASE)


def decompor_consulta_composta(consulta: str, max_subconsultas: int = 3) -> list[str]:
    """Decompõe perguntas longas/compostas em sub-consultas para evitar diluição do embedding."""
    limpa = consulta.strip()
    if len(limpa) < 45:
        return [limpa]

    partes = [p.strip(" ?.,;") for p in _RE_SEPARADOR_COMPOSTO.split(limpa) if p.strip()]
    subconsultas_validas = [p for p in partes if len(p) >= 18 and len(p.split()) >= 3]
    if len(subconsultas_validas) <= 1:
        return [limpa]

    resultado = [limpa]
    for sub in subconsultas_validas:
        if sub not in resultado:
            resultado.append(sub)
        if len(resultado) >= max_subconsultas:
            break
    return resultado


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


_STOPWORDS_FILTRO = frozenset(
    {
        "como", "para", "qual", "quais", "onde", "sobre", "unifei",
        "posso", "fazer", "funciona", "existe", "existem", "sao",
        "que", "com", "uma", "uns", "das", "dos", "nos", "nas", "pelo", "pela",
    }
)


def filtrar_trechos_relevantes(
    trechos: list[ResultadoBuscaOuro],
    minimo: int = 2,
    fator_corte: float = 0.45,
    pergunta: str = "",
) -> list[ResultadoBuscaOuro]:
    """Descarta trechos RAG tangenciais com score baixo ou sem aderência lexical à pergunta."""
    if len(trechos) <= minimo:
        return trechos
    melhor_score = max(t.score for t in trechos)
    if melhor_score <= 0:
        return trechos
    limiar = melhor_score * fator_corte
    filtrados = [t for t in trechos if t.score >= limiar]

    if pergunta.strip():
        termos = {t for t in _normalizar_tokens(pergunta) if len(t) >= 3 and t not in _STOPWORDS_FILTRO}
        if termos:
            com_match = [
                t for t in filtrados
                if _normalizar_tokens(f"{t.titulo} {t.secao} {t.texto[:350]}") & termos
            ]
            if com_match:
                return com_match

    return filtrados if len(filtrados) >= minimo else trechos[:minimo]
