# Testes Unitários e Benchmark RAG (`tests/`)

---

## 1. Suíte de Testes Unitários (`pytest`)

Os testes em `tests/` validam funções puras (FCIS), extratores, limpeza HTML/PDF, repositório DuckDB em memória/temporário e servidor MCP com mocks de transporte HTTP (`httpx.MockTransport`):

```bash
uv run pytest -q
```

### Cobertura por Arquivo de Teste
- `test_extratores_bronze.py` e `test_extrator_arquivos.py`: coleta Bronze e descoberta de links.
- `test_limpeza_html.py`, `test_prata_html.py`: limpeza HTML e geração de chunks FAQ/páginas.
- `test_limpeza_documentos.py`, `test_prata_documentos.py`: extração de texto/OCR e segmentação normativa.
- `test_extrator_notas_corte.py`: parser tabular de notas de corte.
- `test_prata_tutoriais.py`, `test_prata_cursos.py`: extração de tutoriais e catálogo de cursos.
- `test_consulta_expansao.py`, `test_reranker.py`, `test_repositorio_ouro.py`: expansão de consulta, reranking e busca DuckDB.
- `test_prompt_rag.py`, `test_ia_rag.py`, `test_mcp_servidor.py`: prompt anti-alucinação e ferramentas MCP.

---

## 2. Avaliação Contínua / Benchmark (`tests/evals/golden_dataset.json`)

O projeto adota **Evaluation-Driven Development** para medir qualidade de recuperação e geração sem regressões:

```bash
uv run python -m cli.avaliar_rag
```

### Boas Práticas do Benchmark
- **Diversidade de casos:** cobrir perguntas diretas (FAQ), consultas com sinônimos/siglas, consultas numéricas estruturadas (notas de corte/cursos) e perguntas fora de escopo (validação de recusa sem alucinação).
- **Diagnóstico em duas etapas:** avaliar primeiro se o contexto correto foi recuperado (*Retrieval / Hit@K*) antes de ajustar o prompt ou modelo LLM.
