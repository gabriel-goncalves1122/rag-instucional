# Documentação Técnica — Chatbot RAG PRG/UNIFEI

Bem-vindo à documentação modular do projeto **prg-rag** — sistema de Engenharia de Dados (Lakehouse Medalhão) e Inteligência Artificial Aplicada (RAG + FastMCP + Ollama) para atendimento a alunos ingressantes e candidatos da **Pró-Reitoria de Graduação (PRG) da UNIFEI**.

---

## Mapa de Leitura por Módulo

### 1. Arquitetura e Contratos (`01-arquitetura/`)
- **[Visão Geral Lakehouse & FCIS](01-arquitetura/visao-geral-lakehouse-fcis.md)** — Arquitetura Medalhão (Bronze → Prata → Ouro), padrão *Functional Core, Imperative/OO Shell*, grafo acíclico de dependências e diagramas de fluxo.
- **[Contratos e Configuração](01-arquitetura/contratos-e-configuracao.md)** — Fonte única de verdade (`src/core/config.py`), variáveis de ambiente e contratos Pydantic (`MetadadosBronze`, `ChunkPrata`, `CursoEstruturado`, `RegistroNotaCorte`).
- **[Guia de Evolução de Projetos de Software](01-arquitetura/guia-evolucao-projetos-software.md)** — Boas práticas de evolução arquitetural e modularização.
- **ADRs (*Architecture Decision Records*):** [ADR-0001 DuckDB Ouro](01-arquitetura/adr/0001-duckdb-ouro-e-busca-hibrida.md) · [ADR-0002 FastMCP](01-arquitetura/adr/0002-fastmcp-serving-e-ferramentas.md) · [ADR-0003 Embeddings & Reranker](01-arquitetura/adr/0003-embeddings-multilingual-e5-e-reranker.md)

### 2. Domínio e Fontes Oficiais (`02-dominio-e-fontes/`)
- **[Visão Geral e Arquitetura RAG (Levantamento)](02-dominio-e-fontes/visao-geral-e-arquitetura-rag.md)** — Proposta inicial, perfis de usuários e estratégia de ingestão por formato.
- **[Inventário de Tipos de Dados](02-dominio-e-fontes/inventario-tipos-de-dados.md)** — Mapeamento completo das páginas, documentos, editais e tutoriais de `prg.unifei.edu.br`.
- **[Mapeamento de Cursos e Matriz de Contatos](02-dominio-e-fontes/mapeamento-cursos-e-contatos.md)** — Catálogo de cursos de graduação e matriz de encaminhamento para setores da PRG.

### 3. Pipeline de Dados (`03-pipeline-dados/`)
- **[Camada Bronze — Ingestão](03-pipeline-dados/camada-bronze-ingestao.md)** — Extratores por contexto, cliente HTTP assíncrono com certificado ICP-Edu, descoberta de anexos e proveniência SHA-256.
- **[Camada Prata — Processamento](03-pipeline-dados/camada-prata-processamento.md)** — Limpeza HTML, extração de PDF/DOCX com fallback para OCR (`RapidOCR`), extrator tabular de notas de corte (`Parquet`), tutoriais e cursos.
- **[Camada Ouro — Indexação e Busca](03-pipeline-dados/camada-ouro-indexacao.md)** — Banco DuckDB (`prg_rag.duckdb`), embeddings `multilingual-e5-large`, busca híbrida (Vetorial + FTS + RRF), expansão de consultas, reranker e consultas SQL estruturadas.

### 4. Camada IA, MCP e Interface (`04-ia-mcp-e-interface/`)
- **[Servidor MCP e Ferramentas](04-ia-mcp-e-interface/servidor-mcp-e-ferramentas.md)** — Servidor `FastMCP`, ferramentas semânticas e determinísticas (`read_only=True`), cache LRU e endpoints HTTP/SSE.
- **[Prompt RAG e Cliente Ollama](04-ia-mcp-e-interface/prompt-rag-e-ollama.md)** — Engenharia de prompt anti-alucinação, citação obrigatória de fontes e streaming via Ollama.
- **[Interface Web Streamlit](04-ia-mcp-e-interface/interface-streamlit.md)** — Chat interativo em `src/ui/chat_streamlit.py`.

### 5. Operação, Infraestrutura, Testes e Evals (`05-operacao-testes-e-evals/`)
- **[CLI e Orquestração](05-operacao-testes-e-evals/cli-e-automacao.md)** — Execução passo a passo ou completa (`cli.pipeline`) com retomada por etapa.
- **[Infraestrutura e Docker](05-operacao-testes-e-evals/infraestrutura-e-docker.md)** — Gerenciamento com Astral `uv`, `Dockerfile` e certificados RNP/ICP-Edu.
- **[Testes e Benchmark RAG](05-operacao-testes-e-evals/testes-e-benchmark-rag.md)** — Suíte `pytest` (58 testes unitários) e avaliação contínua com `golden_dataset.json` + `avaliar_rag.py`.
- **[Runbooks Operacionais](05-operacao-testes-e-evals/runbooks.md)** — Diagnóstico e recuperação de incidentes (Ollama, certificado ICP-Edu, reindexação Ouro).
