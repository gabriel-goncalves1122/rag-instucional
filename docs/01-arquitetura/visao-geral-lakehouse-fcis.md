# Visão Geral da Arquitetura — Lakehouse Medalhão + FCIS

O projeto **prg-rag** adota uma arquitetura híbrida que separa estritamente a **Engenharia de Dados (ETL Medalhão)** da **Camada de Consumo de IA (FastMCP + Ollama + Streamlit)**, seguindo o padrão **FCIS (*Functional Core, Imperative/OO Shell*)**.

---

## 1. Fluxo de Dados (Arquitetura Medalhão)

```mermaid
flowchart LR
    Web["prg.unifei.edu.br / OwnCloud / Drive"] --> Bronze["Camada Bronze (data/bronze/)\nHTML, PDF, DOC originais + SHA-256"]
    Bronze --> Prata["Camada Prata (data/prata/)\nChunks JSONL + Parquet (notas_corte, cursos)"]
    Prata --> Ouro["Camada Ouro (data/ouro/vetorial/prg_rag.duckdb)\nEmbeddings 1024d + FTS + Tabelas Estruturadas"]
    Ouro -->|"read_only=True"| MCP["Camada IA (src/ia/mcp_servidor.py)\nFastMCP + Reranker + Ollama"]
    MCP --> UI["Interface (src/ui/chat_streamlit.py)"]
```

### Princípios das Camadas
1. **Bronze (`data/bronze/`):** imutável, isolada por contexto (`cops`, `cursos`, `documentos`, `faqs`, `institucional`, `servicos`, `tutoriais`), com escrita atômica (`.tmp` + `.replace()`) e rastreabilidade via `*__proveniencia.json`.
2. **Prata (`data/prata/`):** texto limpo, deduplicado e segmentado em chunks JSONL (`chunks_*.jsonl`) + datasets estruturados (`notas_corte.parquet`, `cursos.json`). 100% reconstruível a partir da Bronze.
3. **Ouro (`data/ouro/`):** banco analítico e vetorial **DuckDB** (`prg_rag.duckdb`) otimizado para serving (busca híbrida vetorial + FTS + tabelas SQL para consultas exatas). 100% reconstruível a partir da Prata.

---

## 2. Padrão FCIS (*Functional Core, Imperative/OO Shell*)

- **Núcleo Funcional (`src/processamento/limpeza_*.py`, `src/indexacao/consulta_expansao.py`):** funções puras, sem estado e sem I/O (`str -> str`, `str -> list[str]`), testáveis em milissegundos no `pytest` sem rede ou banco.
- **Casca Imperativa / OO (`src/ingestao/comum/cliente_http.py`, `src/indexacao/repositorio_duckdb.py`):** gerencia ciclo de vida real (clientes HTTP assíncronos, conexões DuckDB com Context Manager `__enter__`/`__exit__`).

---

## 3. Grafo Acíclico de Dependências

A regra de dependência é unidirecional (*"a seta nunca volta"*):

```mermaid
flowchart TD
    UI["src/ui/ (Streamlit)"] --> IA["src/ia/ (FastMCP, Ollama, Prompt)"]
    CLI["src/cli/ (Orquestração e Evals)"] --> IA
    CLI --> Ingestao["src/ingestao/ (Bronze)"]
    CLI --> Proc["src/processamento/ (Prata)"]
    CLI --> Index["src/indexacao/ (Ouro / DuckDB)"]
    IA --> Index
    Ingestao --> Core["src/core/ (config.py, modelos.py)"]
    Proc --> Core
    Index --> Core
    Proc --> Ingestao
```

> **Desacoplamento crítico:** `src/ia/` **nunca** importa bibliotecas de ETL/parsing (`pymupdf`, `python-docx`, `beautifulsoup4`) e acessa o DuckDB exclusivamente com `read_only=True`.
