# Assistente Virtual PRG / UNIFEI (RAG + FastMCP)

Chatbot baseado em **RAG (*Retrieval-Augmented Generation*)** para auxiliar **alunos ingressantes** e **futuros alunos** da Universidade Federal de Itajubá (UNIFEI) com dúvidas sobre processos seletivos (SISU, Vestibular, Seriado, Transferências), matrícula digital, SIGAA, normas acadêmicas, estágios e cursos de graduação.

---

## Arquitetura (Medalhão + Serving IA)

```text
Portal PRG/UNIFEI ──▶ [Bronze] data/bronze/ (HTMLs + PDFs + proveniência SHA-256)
                         │
                         ▼
                      [Prata]  data/prata/  (JSONLs limpos + OCR + 49 cursos estruturados)
                         │
                         ▼
                      [Ouro]   data/ouro/   (DuckDB híbrido: Vetorial + BM25 + cursos_ouro)
                         │
                         ▼
                 [Serving IA]  FastMCP (read_only=True) + Ollama (qwen2.5:7b) + Streamlit UI
```

### Estrutura do Projeto

- `src/core/`: configuração ancorada ([config.py](src/core/config.py)), logging estruturado e contratos Pydantic ([modelos.py](src/core/modelos.py)).
- `src/ingestao/`: extratores assíncronos por contexto (`faqs`, `cursos`, `documentos`, `cops`, `servicos`, `tutoriais`, `institucional`) com idempotência por `sha256`.
- `src/processamento/`: limpeza pura de HTML/Elementor, PDFs/DOCX (`pymupdf`/`python-docx`), OCR (`RapidOCR`) para editais/tutoriais e extração estruturada de cursos.
- `src/indexacao/`: embeddings locais (`fastembed`), repositório híbrido DuckDB (`array_cosine_similarity` + FTS/BM25 via RRF) e expansão/contextualização de consultas.
- `src/ia/`: servidor `FastMCP` (`buscar_base_prg`, `responder_duvida_prg`, `consultar_curso`, `indicar_setor_atendimento`, `/health`, `/chat/stream`) + cliente Ollama.
- `src/ui/`: interface web em Streamlit com streaming de resposta e fontes clicáveis.
- `src/cli/`: orquestrador único ([pipeline.py](src/cli/pipeline.py)) e avaliador ([avaliar_rag.py](src/cli/avaliar_rag.py)).

---

## Métricas e Validação

- **Testes automatizados (`uv run pytest`):** **34/34 testes passando**.
- **Avaliação de Retrieval (*Golden Dataset* com 27 perguntas):**
  - **Hit@3:** `92.6%` (`25/27`)
  - **Hit@5:** `96.3%` (`26/27`)
  - **MRR:** `0.812`

---

## Como Rodar com Docker Compose (Recomendado)

```powershell
# 1. Crie o arquivo de ambiente
Copy-Item .env.example .env

# 2. Suba Ollama, FastMCP e Streamlit
docker compose up -d --build
```

- **Interface Web (Streamlit):** `http://localhost:8501`
- **Servidor FastMCP:** `http://localhost:8000/mcp` (healthcheck em `/health`)

Para rodar o pipeline completo de atualização de dados (`Bronze → Prata → Ouro`) via Docker:

```powershell
docker compose --profile etl run --rm pipeline
```

---

## Desenvolvimento Local (`uv`)

```powershell
uv sync
uv run pytest
uv run python -m cli.pipeline --a-partir-de prata
uv run python -m cli.avaliar_rag
```

---

## Documentação de Pesquisa

- [01 — Visão Geral e Arquitetura RAG](docs/01-visao-geral-e-arquitetura-rag.md)
- [02 — Inventário Completo por Tipo de Dado](docs/02-inventario-tipos-de-dados.md)
- [03 — Mapeamento de Cursos e Contatos](docs/03-mapeamento-cursos-e-contatos.md)
- [Guia de Evolução de Projetos de Software](docs/guia-evolucao-projetos-software.md)
