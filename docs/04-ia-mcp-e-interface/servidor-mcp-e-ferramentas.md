# Servidor MCP e Ferramentas (`src/ia/mcp_servidor.py`)

A camada de consumo IA expõe os dados da camada Ouro por meio do protocolo **MCP (*Model Context Protocol*)** usando **FastMCP**, mantendo isolamento total em relação às bibliotecas de ETL e abrindo o banco DuckDB exclusivamente em modo `read_only=True`.

---

## 1. Organização

- **`src/ia/mcp_servidor.py`:** instancia `FastMCP("prg-unifei-rag")`, gerencia cache LRU de respostas (`OrderedDict`), orquestra o roteamento híbrido em `_buscar_trechos_diversos` e expõe ferramentas MCP + rotas HTTP/SSE (`/health`, `/chat/stream`).
- **`src/ia/mcp_ferramentas_estruturadas.py`:** helpers puros para extração de filtros de notas de corte (ano, modalidade, área de cursos) e formatação de resultados estruturados (`CursoEstruturado`, `NotaCorteConsulta`) em trechos de contexto RAG.

---

## 2. Ferramentas MCP Expostas (`@mcp.tool()`)

| Ferramenta | Tipo | Descrição |
|---|---|---|
| `buscar_base_prg` | Busca Híbrida + Reranker | Retorna os `top_k` trechos mais relevantes com filtro opcional de `contexto` e `campus`. |
| `responder_duvida_prg` | RAG Completo (Busca + Ollama) | Resolve contexto de conversa, roteia entre consultas estruturadas (cursos/notas de corte/ranking) e busca híbrida, monta prompt e gera resposta com citações. |
| `consultar_curso` | Determinística (SQL) | Busca curso por nome e campus (`CursoEstruturado`). |
| `listar_cursos_unifei` | Determinística (SQL) | Lista cursos por campus e/ou área de conhecimento. |
| `consultar_notas_corte` | Determinística (SQL) | Consulta notas de corte por curso, ano e modalidade. |
| `consultar_ranking_notas_corte` | Determinística (SQL) | Ranking das maiores/menores notas de corte por ano/campus/modalidade. |
| `indicar_setor_atendimento` | Determinística | Indica o setor e e-mail oficial da PRG para atendimento humano conforme assunto e campus. |

---

## 3. Fluxo de Atendimento em Tempo Real (`responder_duvida_prg`)

```mermaid
sequenceDiagram
    actor Aluno as Aluno / Usuário
    participant UI as Streamlit UI
    participant MCP as FastMCP (mcp_servidor.py)
    participant Ouro as DuckDB Ouro (read_only=True)
    participant LLM as Ollama (qwen2.5:3b)

    Aluno->>UI: Envia pergunta
    UI->>MCP: POST /chat/stream ou tool responder_duvida_prg
    MCP->>MCP: Verifica Cache LRU (pergunta, contexto)
    alt Cache Miss
        MCP->>MCP: _resolver_contexto_conversa (anáforas / troca de assunto)
        MCP->>Ouro: Roteamento: Notas de Corte / Ranking / Cursos / Busca Híbrida + Reranker
        Ouro-->>MCP: Top-K trechos com url_fonte
        MCP->>LLM: montar_mensagens_rag(pergunta, trechos, histórico)
        LLM-->>MCP: Resposta em streaming com citações
    end
    MCP-->>UI: Resposta + fontes oficiais
    UI-->>Aluno: Exibe resposta formatada
```

---

## 4. Segurança e Desacoplamento

- Todas as conexões com `RepositorioOuroDuckDB` em `mcp_servidor.py` passam `read_only=True`.
- `src/ia/` não importa `pymupdf`, `python-docx`, `beautifulsoup4` nem módulos de `src/ingestao/` ou `src/processamento/`.
