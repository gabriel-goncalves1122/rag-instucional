# Camada Ouro — Indexação e Busca (`src/indexacao/`)

A camada Ouro consolida os dados da Prata em um banco **DuckDB** (`data/ouro/vetorial/prg_rag.duckdb`) otimizado para recuperação híbrida (vetorial + lexical) e consultas SQL determinísticas.

---

## 1. Módulos da Camada Ouro

- **`modelos_ouro.py`:** contratos de saída (`ResultadoBuscaOuro`, `NotaCorteConsulta`) e normalização canônica de texto/cursos (`normalizar_sem_acento`, `chave_curso_canonica`).
- **`embedder.py`:** gera embeddings de 1024 dimensões via `fastembed` (`intfloat/multilingual-e5-large`), aplicando prefixos `passage: ` para indexação e `query: ` para consultas.
- **`construtor_esquema_duckdb.py`:** cria e popula as tabelas `chunks_ouro`, `cursos_ouro`, `notas_corte_ouro` e o índice FTS (`PRAGMA create_fts_index`).
- **`repositorio_duckdb.py`:** Context Manager (`RepositorioOuroDuckDB`) que gerencia a conexão DuckDB (incluindo modo `read_only=True` para serving) e delega as buscas.
- **`consultas_duckdb.py`:** executa a **busca híbrida** combinando similaridade de cosseno (`array_cosine_similarity`) com busca full-text (`fts_main_chunks_ouro.match_bm25`), fundindo rankings via **RRF (*Reciprocal Rank Fusion*)**, além de aplicar *boost* por `prioridade_fonte`, correspondência de título e `campus`.
- **`consultas_estruturadas_duckdb.py`:** consultas SQL exatas para cursos (`consultar_cursos_estruturados`, `listar_cursos_por_filtro`), notas de corte (`executar_consulta_notas_corte`, `consultar_ranking_notas_corte`) e documentos por tema.
- **`consulta_expansao.py`:** funções puras para expansão de sinônimos/siglas da UNIFEI (ex.: SIGAA, COPS, SISU, RU), detecção de campus, decomposição de perguntas compostas e resolução de anáforas/troca de assunto em histórico de conversa.
- **`reranker.py`:** reordenação semântica opcional via cross-encoder (`BAAI/bge-reranker-v2-m3-int8`) controlada por `RERANKER_ATIVO`.

---

## 2. Pipeline de Busca Híbrida e Reranking

```mermaid
flowchart LR
    Q["Pergunta do Usuário"] --> Exp["Expansão & Decomposição\n(consulta_expansao.py)"]
    Exp --> Emb["Embedding 1024d\n(multilingual-e5-large)"]
    Exp --> FTS["Busca Lexical\n(DuckDB FTS / BM25)"]
    Emb --> Vec["Similaridade Cosseno\n(chunks_ouro)"]
    Vec --> RRF["Fusão RRF + Boost\n(prioridade_fonte, título, campus)"]
    FTS --> RRF
    RRF --> Rerank["Reranker Cross-Encoder\n(bge-reranker-v2-m3-int8)"]
    Rerank --> TopK["Top-K Trechos"]
```

---

## 3. Modelo de Dados no DuckDB (`prg_rag.duckdb`)

```mermaid
erDiagram
    chunks_ouro {
        VARCHAR chunk_id PK
        VARCHAR contexto
        VARCHAR slug
        VARCHAR tipo_conteudo
        VARCHAR titulo
        VARCHAR secao
        VARCHAR campus
        DOUBLE prioridade_fonte
        VARCHAR texto
        VARCHAR url_fonte
        INTEGER ano_vigencia
        FLOAT_ARRAY embedding "1024 dims"
    }
    cursos_ouro {
        VARCHAR slug PK
        VARCHAR nome
        VARCHAR campus
        VARCHAR unidade_academica
        VARCHAR coordenador
        VARCHAR duracao
        VARCHAR turno
        VARCHAR email
        VARCHAR url_curso
    }
    notas_corte_ouro {
        INTEGER ano
        VARCHAR processo
        VARCHAR campus
        VARCHAR curso
        INTEGER vagas
        INTEGER candidatos
        DOUBLE relacao_cand_vaga
        VARCHAR modalidade
        DOUBLE nota_corte
        VARCHAR slug_origem
    }
```
