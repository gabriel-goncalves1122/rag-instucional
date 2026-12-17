# Changelog

Todas as mudanças notáveis neste projeto serão documentadas neste arquivo, seguindo o formato [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).

## [0.1.0] - 2026-12-17

### Adicionado
- **Camada Bronze (`src/ingestao/`):** coletores assíncronos para páginas HTML e anexos (PDF/DOC/DOCX) da PRG/UNIFEI, com escrita atômica, proveniência SHA-256 e certificado RNP/ICP-Edu.
- **Camada Prata (`src/processamento/`):** limpeza HTML, extração multi-estratégia de PDF/DOCX com fallback para `RapidOCR`, extrator tabular de notas de corte (`Parquet`), tutoriais e catálogo de cursos.
- **Camada Ouro (`src/indexacao/`):** banco DuckDB (`prg_rag.duckdb`) com busca híbrida (Vetorial 1024d + FTS/BM25 + RRF), expansão de consultas, reranker cross-encoder e consultas SQL estruturadas.
- **Camada IA & UI (`src/ia/`, `src/ui/`):** servidor `FastMCP` (`read_only=True`), cliente Ollama com streaming, prompt anti-alucinação e interface web Streamlit.
- **Qualidade & Docs:** suíte com 58 testes unitários (`pytest`), benchmark `golden_dataset.json`, `Dockerfile` com `uv` e documentação modular em `docs/` (incluindo ADRs e Runbooks).
