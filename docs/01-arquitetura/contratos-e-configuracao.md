# Contratos de Dados e Configuração Centralizada

Toda a configuração de caminhos, versões de parser e parâmetros de modelos reside em [`src/core/config.py`](../../src/core/config.py), enquanto os contratos de borda Pydantic residem em [`src/core/modelos.py`](../../src/core/modelos.py) e [`src/indexacao/modelos_ouro.py`](../../src/indexacao/modelos_ouro.py).

---

## 1. Caminhos e Constantes (`src/core/config.py`)

Todos os diretórios são ancorados dinamicamente via `Path(__file__).resolve().parents[2]`:

| Constante | Valor / Caminho Padrão | Descrição |
|---|---|---|
| `RAIZ_PROJETO` | Raiz do repositório | Âncora para todos os caminhos |
| `DIRETORIO_BRONZE` | `data/bronze` | Arquivos brutos imutáveis |
| `DIRETORIO_PRATA` | `data/prata` | Chunks JSONL e Parquet |
| `CAMINHO_BANCO_OURO` | `data/ouro/vetorial/prg_rag.duckdb` | Banco vetorial e relacional |
| `CAMINHO_CERT_ICPEDU` | `infra/certs/rnp_icpedu_gr46_2025.pem` | Certificado CA RNP/ICP-Edu |
| `VERSAO_PARSER_HTML` | `"2.1.0"` | Versão do parser HTML |
| `VERSAO_PARSER_DOCS` | `"2.1.0"` | Versão do parser PDF/DOCX/OCR |
| `DIMENSAO_EMBEDDING` | `1024` | Dimensão do vetor (`multilingual-e5-large`) |

### Variáveis de Ambiente Suportadas

| Variável | Padrão | Uso |
|---|---|---|
| `MODELO_EMBEDDING` | `intfloat/multilingual-e5-large` | Modelo `fastembed` para chunks e consultas |
| `MODELO_RERANKER` | `BAAI/bge-reranker-v2-m3-int8` | Modelo cross-encoder de reranking |
| `RERANKER_ATIVO` | `"1"` (`True`) | Habilita/desabilita reranking (`"1"` ativo) |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Endpoint do servidor Ollama |
| `OLLAMA_MODEL` | `qwen2.5:3b` | Modelo LLM usado pelo RAG |
| `MCP_HOST` | `0.0.0.0` | Host de bind do servidor FastMCP |
| `MCP_PORT` | `8000` | Porta HTTP/SSE do servidor FastMCP |

---

## 2. Contratos Pydantic (`src/core/modelos.py`)

### `MetadadosBronze`
Registra cada arquivo coletado na camada Bronze (`*__proveniencia.json`):
- `contexto`, `slug`, `url` (`HttpUrl`), `status_code` (`100..599`), `sha256` (64 chars), `coletado_em_utc`, `caminho_html`.

### `ChunkPrata`
Unidade básica de texto na camada Prata (`chunks_*.jsonl`):
- Identificação: `chunk_id`, `contexto`, `slug`, `tipo_conteudo`.
- Conteúdo e contexto: `titulo`, `secao`, `campus` (padrão `"geral"`), `prioridade_fonte` (`> 0.0`), `texto`.
- Rastreabilidade: `url_fonte` (`HttpUrl`), `links_referenciados`, `hash_conteudo` (SHA-256), `versao_parser`, `ano_vigencia` (`1990..2100 | None`).

### `CursoEstruturado` e `RegistroNotaCorte`
Contratos tabulares estritos para consultas determinísticas na Prata e na Ouro:
- `CursoEstruturado`: `slug`, `nome`, `campus`, `unidade_academica`, `coordenador`, `duracao`, `turno`, `email`, `url_curso`, `url_ppc_sigaa`, `url_emec`.
- `RegistroNotaCorte`: `ano` (`2010..2100`), `processo`, `campus`, `curso`, `vagas`, `candidatos`, `relacao_cand_vaga`, `modalidade`, `nota_corte` (`> 0.0`), `url_fonte`, `slug_origem`.
