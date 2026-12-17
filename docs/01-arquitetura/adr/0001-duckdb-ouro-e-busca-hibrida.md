# ADR-0001: DuckDB na Camada Ouro com Busca Híbrida e Consultas Estruturadas

- **Status:** Aceito
- **Data:** 2026-12-16

## Contexto
O projeto precisa armazenar embeddings de 1024 dimensões, índice full-text (BM25) em português e tabelas relacionais exatas (`cursos_ouro`, `notas_corte_ouro`) em ambiente local/institucional leve, sem depender de infraestrutura externa complexa (ex.: Postgres + pgvector + Elasticsearch).

## Decisão
Adotar **DuckDB** (`data/ouro/vetorial/prg_rag.duckdb`) como motor único da camada Ouro, combinando:
1. Busca vetorial por similaridade de cosseno (`array_cosine_similarity`).
2. Busca lexical via extensão `fts` (`match_bm25`).
3. Fusão de rankings por **RRF (*Reciprocal Rank Fusion*)**.
4. Consultas SQL determinísticas para cursos e notas de corte.

## Consequências
- **Positivas:** zero servidores extras de banco; arquivo único reconstruível a partir da Prata; suporte nativo a modo `read_only=True` no serving.
- **Negativas:** escrita concorrente limitada (mitigada separando o job de construção `cli.construir_ouro` do serving `read_only=True`).
