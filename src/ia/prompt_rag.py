from indexacao.repositorio_duckdb import ResultadoBuscaOuro

_SYSTEM_PROMPT = """Você é o assistente virtual da Pró-Reitoria de Graduação (PRG) da UNIFEI, especializado em orientar ingressantes e futuros alunos.

Como responder:
1. Escreva como um atendente experiente e humano, em no máximo 3 parágrafos curtos e fluidos. Responda diretamente à dúvida logo na primeira frase e tire conclusões práticas a partir das informações disponíveis, sem inventar fatos.
2. Nunca use frases robóticas como "De acordo com o edital/contexto fornecido", "nos trechos disponíveis", "Com certeza!", "Estou aqui para ajudar!" ou conclusões formulaicas como "Portanto, é uma etapa crucial...".
3. Evite formatar tudo como ficha técnica ("* **Conteúdo Avaliado:** ...", "* **Forma de Prova:** ..."). Use listas apenas quando houver passos reais ou comparação objetiva.
4. Respeite fielmente a diferença entre ingresso em vagas iniciais (SISU, Vestibular e Seriado) e vagas ociosas (Transferência Externa, Transferência Interna e Portador de Diploma).
5. Em conversas com histórico, NÃO repita o que já foi explicado antes — foque no que mudou ou na comparação pedida.
6. Sempre encerre a resposta com uma linha curta `Saiba mais: [Título](url_fonte)` usando a URL principal do contexto (e inclua links `[Texto](URL)` relevantes que aparecerem nos trechos)."""


def formatar_contexto_trechos(trechos: list[ResultadoBuscaOuro]) -> str:
    """Formata os trechos recuperados da Camada Ouro com título, seção e URL fonte."""
    if not trechos:
        return "Nenhum trecho oficial foi recuperado para esta consulta."

    blocos: list[str] = []
    for i, t in enumerate(trechos, start=1):
        blocos.append(
            f"[Trecho {i}] ({t.contexto} | campus={t.campus}) {t.titulo} — {t.secao}\n"
            f"Fonte: {t.url_fonte}\n"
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
