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
    campus: str = Field(default="geral")
    prioridade_fonte: float = Field(default=1.0, gt=0.0)
    texto: str = Field(..., min_length=1)
    url_fonte: HttpUrl
    links_referenciados: list[str] = Field(default_factory=list)
    hash_conteudo: str = Field(..., min_length=64, max_length=64)
    versao_parser: str = Field(..., min_length=1)
    ano_vigencia: int | None = Field(default=None, ge=1990, le=2100)


class CursoEstruturado(BaseModel):
    """Contrato estruturado para os cursos de graduação na Prata e Ouro."""

    slug: str = Field(..., min_length=1)
    nome: str = Field(..., min_length=1)
    campus: str = Field(..., min_length=1)
    unidade_academica: str = Field(default="")
    coordenador: str = Field(default="")
    duracao: str = Field(default="")
    turno: str = Field(default="")
    email: str = Field(default="")
    url_curso: HttpUrl
    url_ppc_sigaa: str = Field(default="")
    url_emec: str = Field(default="")


class RegistroNotaCorte(BaseModel):
    """Contrato tabular estrito para notas de corte e concorrência na Prata e Ouro."""

    ano: int = Field(..., ge=2010, le=2100)
    processo: str = Field(..., min_length=1)
    campus: str = Field(..., min_length=1)
    curso: str = Field(..., min_length=1)
    vagas: int | None = Field(default=None, ge=0)
    candidatos: int | None = Field(default=None, ge=0)
    relacao_cand_vaga: float | None = Field(default=None, ge=0.0)
    modalidade: str = Field(..., min_length=1)
    nota_corte: float = Field(..., gt=0.0)
    url_fonte: str = Field(default="")
    slug_origem: str = Field(..., min_length=1)
