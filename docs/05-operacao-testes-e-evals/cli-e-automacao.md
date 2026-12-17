# CLI e Orquestração do Pipeline (`src/cli/`)

Todos os comandos devem ser executados via **Astral `uv`** a partir da raiz do projeto (com `PYTHONPATH=src` ou instalação editável via `uv sync`).

---

## 1. Orquestrador Completo (`src/cli/pipeline.py`)

Executa sequencialmente as etapas `bronze_html` → `bronze_arquivos` → `prata` → `ouro`, com imports *lazy* por etapa e suporte a retomada via `--a-partir-de`:

```bash
# Pipeline completo
uv run python -m cli.pipeline

# Retomar a partir da camada Prata
uv run python -m cli.pipeline --a-partir-de prata

# Reconstruir apenas a camada Ouro
uv run python -m cli.pipeline --a-partir-de ouro
```

---

## 2. CLIs Individuais

| Comando | Descrição |
|---|---|
| `uv run python -m cli.coletar_bronze` | Coleta páginas HTML da PRG para `data/bronze/`. |
| `uv run python -m cli.coletar_arquivos` | Descobre e baixa PDFs/DOCs/DOCXs anexos para `data/bronze/`. |
| `uv run python -m cli.processar_prata` | Limpa HTMLs, documentos, tutoriais, cursos e notas de corte para `data/prata/`. |
| `uv run python -m cli.construir_ouro` | Gera embeddings e popula `data/ouro/vetorial/prg_rag.duckdb`. |
| `uv run python -m cli.avaliar_rag` | Executa o benchmark de avaliação contra `tests/evals/golden_dataset.json`. |
