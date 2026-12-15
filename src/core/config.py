from pathlib import Path

RAIZ_PROJETO: Path = Path(__file__).resolve().parents[2]
DIRETORIO_DADOS: Path = RAIZ_PROJETO / "data"
ARQUIVO_LOG: Path = RAIZ_PROJETO / "pipeline.log"
DIRETORIO_BRONZE: Path = DIRETORIO_DADOS / "bronze"
DIRETORIO_PRATA: Path = DIRETORIO_DADOS / "prata"
DIRETORIO_OURO: Path = DIRETORIO_DADOS / "ouro"
CAMINHO_BANCO_OURO: Path = DIRETORIO_OURO / "vetorial" / "prg_rag.duckdb"
VERSAO_PARSER_HTML: str = "1.0.0"
VERSAO_PARSER_DOCS: str = "1.0.0"
MODELO_EMBEDDING: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DIMENSAO_EMBEDDING: int = 384
