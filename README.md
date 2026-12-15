# Chatbot RAG — Pró-Reitoria de Graduação (PRG / UNIFEI)

Pipeline Lakehouse (camadas **Bronze** e **Prata**) e base para um **chatbot baseado em RAG (Retrieval-Augmented Generation)** voltado a **alunos ingressantes** e **futuros alunos** (SISU, Vestibular, Seriado e Transferências) da **Universidade Federal de Itajubá (UNIFEI)**.

- **Fonte principal:** [`https://prg.unifei.edu.br/`](https://prg.unifei.edu.br/)
- **Descrição do projeto:** *Pipeline Lakehouse (Bronze/Prata) e base RAG para atendimento de alunos ingressantes e candidatos da PRG/UNIFEI.*

---

## Arquitetura

O projeto segue a **Arquitetura Medalhão** combinada com o padrão **FCIS (*Functional Core, Imperative/OO Shell*)**:

- **Camada Bronze (`data/bronze/`):** armazenamento imutável dos documentos originais (`.html`, `.pdf`, `.doc`) isolados por contexto (`cops`, `cursos`, `documentos`, `faqs`, `institucional`, `servicos`, `tutoriais`), com escrita atômica (`.tmp` + `.replace()`) e rastreabilidade por SHA-256 (`*__proveniencia.json`).
- **Camada Prata (`data/prata/`):** extração, limpeza e segmentação de texto em chunks estruturados (`chunks_faqs.jsonl`, `chunks_paginas.jsonl`) com metadados completos (`chunk_id`, `contexto`, `slug`, `secao`, `hash_conteudo`, `versao_parser`).
- **Núcleo Funcional (`src/prg_rag/processamento/limpeza_html.py`):** funções puras e determinísticas para limpeza de HTML, extração de acordeões Elementor e segmentação de texto.

---

## Estrutura do Projeto

```text
├── docs/                   # Documentação de levantamento e arquitetura
├── src/prg_rag/
│   ├── cli/                # Scripts de linha de comando (Bronze e Prata)
│   ├── core/               # Configurações centralizadas e logging
│   ├── ingestao/           # Cliente HTTP async, descoberta de documentos e escritor Bronze
│   ├── processamento/      # Núcleo puro de limpeza HTML e geração da camada Prata
│   └── modelos.py          # Contratos Pydantic (MetadadosBronze, ChunkPrata)
├── tests/                  # Testes unitários (pytest)
├── pyproject.toml          # Dependências e configuração do projeto (uv)
└── uv.lock                 # Lockfile reproduzível
```

---

## Como Executar

O projeto utiliza exclusivamente o **Astral `uv`**:

```bash
# Instalar dependências
uv sync

# Executar testes unitários
uv run pytest -q

# Coletar páginas HTML para a camada Bronze
uv run python -m prg_rag.cli.coletar_bronze

# Coletar documentos anexos (PDF/DOC) para a camada Bronze
uv run python -m prg_rag.cli.coletar_arquivos

# Processar HTMLs da Bronze para chunks na camada Prata
uv run python -m prg_rag.cli.processar_prata
```

---

## Documentação de Apoio

1. [Visão Geral e Arquitetura RAG](docs/01-visao-geral-e-arquitetura-rag.md)
2. [Inventário Completo por Tipo de Dado](docs/02-inventario-tipos-de-dados.md)
3. [Mapeamento de Cursos e Matriz de Contatos](docs/03-mapeamento-cursos-e-contatos.md)
