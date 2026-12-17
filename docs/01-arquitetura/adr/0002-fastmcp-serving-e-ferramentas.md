# ADR-0002: FastMCP para Serving e Ferramentas Determinísticas

- **Status:** Aceito
- **Data:** 2026-12-16

## Contexto
Consultas sobre notas de corte, rankings e catálogo de cursos exigem precisão numérica e estrutural. Deixar o LLM extrair esses valores apenas de texto livre aumenta o risco de alucinação.

## Decisão
Expor a camada de consumo de IA via **FastMCP** (`src/ia/mcp_servidor.py`), oferecendo:
- Ferramentas determinísticas tipadas (`consultar_curso`, `listar_cursos_unifei`, `consultar_notas_corte`, `consultar_ranking_notas_corte`, `indicar_setor_atendimento`).
- Roteamento híbrido em `responder_duvida_prg` que injeta resultados estruturados antes da geração.
- Acesso ao DuckDB estritamente com `read_only=True` e sem imports de ETL/PDF.

## Consequências
- **Positivas:** respostas numéricas exatas, menor alucinação, compatibilidade com clientes MCP padrão e interface HTTP/SSE (`/chat/stream`).
- **Negativas:** requer manutenção das regras de roteamento e filtros em `src/ia/mcp_ferramentas_estruturadas.py`.
