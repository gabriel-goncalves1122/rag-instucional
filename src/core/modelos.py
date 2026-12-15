from datetime import datetime
from pydantic import BaseModel, Field, HttpUrl


class MetadadosBronze(BaseModel):
    """Contrato de metadados para páginas brutas armazenadas na camada Bronze."""

    contexto: str = Field(..., min_length=1)
    slug: str = Field(..., min_length=1)
    url: HttpUrl
    status_code: int = Field(..., ge=100, le=599)
    sha256: str = Field(..., min_length=64, max_length=64)
    coletado_em_utc: datetime
    caminho_html: str = Field(..., min_length=1)


class ChunkPrata(BaseModel):
    """Contrato de chunk limpo armazenado na camada Prata (JSONL)."""

    chunk_id: str = Field(..., min_length=1)
    contexto: str = Field(..., min_length=1)
    slug: str = Field(..., min_length=1)
    tipo_conteudo: str = Field(..., min_length=1)
    titulo: str = Field(..., min_length=1)
    secao: str = Field(default="")
    texto: str = Field(..., min_length=1)
    url_fonte: HttpUrl
    links_referenciados: list[str] = Field(default_factory=list)
    hash_conteudo: str = Field(..., min_length=64, max_length=64)
    versao_parser: str = Field(..., min_length=1)
