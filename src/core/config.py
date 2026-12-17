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
VERSAO_PARSER_HTML: str = "2.1.0"
VERSAO_PARSER_DOCS: str = "2.1.0"
MODELO_EMBEDDING: str = os.getenv(
    "MODELO_EMBEDDING",
    "intfloat/multilingual-e5-large",
)
DIMENSAO_EMBEDDING: int = 1024
MODELO_RERANKER: str = os.getenv(
    "MODELO_RERANKER",
    "BAAI/bge-reranker-v2-m3-int8",
)
RERANKER_ATIVO: bool = os.getenv("RERANKER_ATIVO", "1") == "1"

OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
MCP_HOST: str = os.getenv("MCP_HOST", "0.0.0.0")
MCP_PORT: int = int(os.getenv("MCP_PORT", "8000"))
RATE_LIMIT_POR_MINUTO: int = int(os.getenv("RATE_LIMIT_POR_MINUTO", "12"))
RATE_LIMIT_POR_HORA: int = int(os.getenv("RATE_LIMIT_POR_HORA", "60"))
MAX_FILA_LLM: int = int(os.getenv("MAX_FILA_LLM", "4"))
CORS_ORIGINS: list[str] = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:8000,http://localhost:8501,https://prg.unifei.edu.br,https://unifei.edu.br",
    ).split(",")
    if o.strip()
]
