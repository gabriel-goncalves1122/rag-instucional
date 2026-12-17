# ADR-0003: Embeddings `multilingual-e5-large` e Reranker `bge-reranker-v2-m3-int8`

- **Status:** Aceito
- **Data:** 2026-12-16

## Contexto
O corpus da PRG/UNIFEI é majoritariamente em português brasileiro, com terminologia acadêmica e normativa específica (SIGAA, SISU, COPS, editais, portarias).

## Decisão
Adotar `intfloat/multilingual-e5-large` (1024 dimensões, via `fastembed`) com prefixos `passage: ` / `query: ` e reordenação opcional via `BAAI/bge-reranker-v2-m3-int8` (`RERANKER_ATIVO=1`).

## Consequências
- **Positivas:** alta qualidade semântica em português sem custo de API externa de embeddings; execução local reproduzível.
- **Negativas:** maior consumo de RAM/CPU na primeira carga dos modelos (mitigado por cache `lru_cache` e flag `RERANKER_ATIVO`).
