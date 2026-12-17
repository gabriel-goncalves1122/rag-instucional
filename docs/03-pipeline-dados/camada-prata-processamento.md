# Camada Prata — Processamento (`src/processamento/`)

A camada Prata transforma os artefatos brutos da Bronze em **texto limpo, normalizado e segmentado** (`ChunkPrata` em JSONL) e em **datasets tabulares estruturados** (`notas_corte.parquet`, `cursos.json`).

---

## 1. Módulos e Responsabilidades

| Módulo | Responsabilidade |
|---|---|
| `limpeza_html.py` | Funções puras para limpeza HTML (`BeautifulSoup`), extração de acordeões Elementor, inferência de campus/prioridade e segmentação com sobreposição. |
| `prata_html.py` | Orquestra a conversão de páginas HTML da Bronze para `data/prata/faqs/chunks_faqs.jsonl` e `data/prata/paginas/chunks_paginas.jsonl` (com parse único por página). |
| `limpeza_documentos.py` | Detecção de formato por *magic bytes*, remoção de cabeçalhos/rodapés repetidos, extração de ano de vigência e segmentação por estrutura normativa (Art./§/Incisos). |
| `prata_documentos.py` | Extração multi-estratégia de PDFs e DOCX, integração com OCR (`RapidOCR`) e extrator de notas de corte. |
| `prata_documentos_io.py` | Leitura de proveniência Bronze, cache incremental da Prata (`manifesto`) e escrita atômica JSONL. |
| `extrator_notas_corte.py` | Parser tabular para PDFs de notas de corte e concorrência (COPS/SISU), gerando `data/prata/cops/notas_corte.parquet` + chunks resumo. |
| `prata_tutoriais.py` | Extração de texto e OCR em tutoriais visuais. |
| `prata_cursos.py` | Extração estruturada do catálogo de cursos (`CursoEstruturado`) para `data/prata/cursos/cursos.json`. |

---

## 2. Estratégia de Extração de PDFs (`prata_documentos.py`)

```mermaid
flowchart TD
    PDF["Arquivo PDF / DOC"] --> Magic{"Magic Bytes"}
    Magic -->|PDF| Notas{"É tabela de Notas de Corte?"}
    Notas -->|Sim| Tabular["extrator_notas_corte.py\n-> notas_corte.parquet + resumo"]
    Notas -->|Não| Md["pymupdf4llm.to_markdown()\n(fallback: get_text)"]
    Md --> Valido{"Conteúdo válido?"}
    Valido -->|Sim| Norm["Limpeza + Segmentação Normativa"]
    Valido -->|Não (PDF escaneado)| OCR["RapidOCR (até 20 págs, 150 DPI)"]
    OCR --> Norm
    Magic -->|DOCX| Docx["python-docx (parágrafos + tabelas)"]
    Magic -->|HTML de erro/redirect| HTML["limpeza_html.extrair_texto_principal()"]
```

- **Processamento Incremental (`prata_documentos_io.py`):** utiliza um manifesto de hashes + `VERSAO_PARSER_DOCS`; documentos inalterados reutilizam os chunks e registros de notas em cache sem reprocessamento de PDF/OCR.
