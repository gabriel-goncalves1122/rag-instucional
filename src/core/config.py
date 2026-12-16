import os
from pathlib import Path

RAIZ_PROJETO: Path = Path(__file__).resolve().parents[2]
DIRETORIO_DADOS: Path = RAIZ_PROJETO / "data"
ARQUIVO_LOG: Path = RAIZ_PROJETO / "pipeline.log"
DIRETORIO_BRONZE: Path = DIRETORIO_DADOS / "bronze"
DIRETORIO_PRATA: Path = DIRETORIO_DADOS / "prata"
DIRETORIO_OURO: Path = DIRETORIO_DADOS / "ouro"
CAMINHO_BANCO_OURO: Path = DIRETORIO_OURO / "vetorial" / "prg_rag.duckdb"
CAMINHO_CERT_ICPEDU: Path = RAIZ_PROJETO / "infra" / "certs" / "rnp_icpedu_gr46_2025.pem"
VERSAO_PARSER_HTML: str = "2.0.0"
VERSAO_PARSER_DOCS: str = "2.0.0"
MODELO_EMBEDDING: str = os.getenv(
    "MODELO_EMBEDDING",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
)
DIMENSAO_EMBEDDING: int = 384

OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
MCP_HOST: str = os.getenv("MCP_HOST", "0.0.0.0")
MCP_PORT: int = int(os.getenv("MCP_PORT", "8000"))
