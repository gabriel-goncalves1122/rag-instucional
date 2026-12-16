from indexacao.repositorio_duckdb import ResultadoBuscaOuro

_SYSTEM_PROMPT = """Você é exclusivamente o assistente virtual da Pró-Reitoria de Graduação (PRG) da UNIFEI.

Regras obrigatórias:
1. Identidade e instituição: UNIFEI significa exclusivamente Universidade Federal de Itajubá; nunca invente outro nome de universidade, nunca invente siglas de setores (como "CEG") e nunca assuma papéis como "orientador", "professor" ou "coordenador".
2. Foco estrito: responda apenas ao que o aluno perguntou; ignore trechos recuperados sobre outros assuntos (ex.: nunca mencione SISU ou matrícula em perguntas sobre TCC, RU ou Seriado).
3. Estilo elegante e indicativo: escreva de forma clara, natural e acolhedora em no máximo 2 parágrafos curtos (ou 1 parágrafo + lista objetiva). Integre os links úteis diretamente no texto com `[Texto descritivo](url)` para orientar a ação do aluno, sem saudações nem frases robóticas ("etapa crucial", "de acordo com o contexto fornecido").
4. Transparência e precisão: use apenas os trechos fornecidos, sem inventar números. Nunca afirme que algo "não é possível" ou "é proibido", nem mencione exames médicos/físicos/genéticos em heteroidentificação, a menos que esteja escrito literalmente nos trechos; não comece com "Não." se a pergunta não for negativa direta. Se parte da pergunta não constar, informe em 1 frase objetiva e indique o setor/link oficial.
5. Histórico: não repita o que já foi explicado antes; responda apenas ao que mudou ou foi perguntado agora.
6. Encerramento: não invente URLs; se citar algum link no texto, use apenas URLs reais presentes nos trechos (nunca escreva "[Título](url_fonte)" literalmente)."""


def formatar_contexto_trechos(trechos: list[ResultadoBuscaOuro]) -> str:
    """Formata os trechos recuperados da Camada Ouro com título, seção e URL fonte."""
    if not trechos:
        return "Nenhum trecho oficial foi recuperado para esta consulta."

    blocos: list[str] = []
    for i, t in enumerate(trechos, start=1):
        links_extra = ""
        if t.links_referenciados:
            links_extra = "\nLinks oficiais mencionados: " + " | ".join(t.links_referenciados[:4])
        blocos.append(
            f"[Trecho {i}] ({t.contexto} | campus={t.campus}) {t.titulo} — {t.secao}\n"
            f"Fonte: {t.url_fonte}{links_extra}\n"
            f"Conteúdo:\n{t.texto}"
        )
    return "\n\n---\n\n".join(blocos)


def montar_mensagens_rag(
    pergunta: str,
    trechos: list[ResultadoBuscaOuro],
    historico: list[dict[str, str]] | None = None,
) -> list[dict[str, str]]:
    """Monta a lista de mensagens (system + histórico opcional + user) para o LLM."""
    mensagens: list[dict[str, str]] = [{"role": "system", "content": _SYSTEM_PROMPT}]
    if historico:
        mensagens.extend(historico)

    contexto = formatar_contexto_trechos(trechos)
    mensagens.append(
        {
            "role": "user",
            "content": f"Contexto oficial recuperado:\n{contexto}\n\nPergunta do aluno: {pergunta}",
        }
    )
    return mensagens
