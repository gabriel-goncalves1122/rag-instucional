from __future__ import annotations

from dataclasses import dataclass
import re
import unicodedata

NOMES_CAMPUS: dict[str, tuple[str, str]] = {
    "itajuba": ("Campus Sede — Itajubá", "Itajubá"),
    "itabira": ("Campus Avançado de Itabira", "Itabira"),
    "pouso_alegre": ("Campus Pouso Alegre", "Pouso Alegre"),
    "ead": ("Educação a Distância (Polos UAB)", "Vários Polos"),
    "semipresencial": ("Modalidade Semipresencial", "Vários Polos"),
    "geral": ("Institucional / Multicampi", "Geral"),
}

NOMES_PROCESSOS: dict[str, str] = {
    "sisu": "Sistema de Seleção Unificada (SISU / ENEM)",
    "vestibular": "Vestibular UNIFEI",
    "seriado": "Processo Seletivo Seriado UNIFEI",
}

DESCRICOES_MODALIDADES: dict[str, str] = {
    "AC": "Ampla Concorrência",
    "LB_EP": "Escola Pública, baixa renda",
    "LB_PPI": "Escola Pública, baixa renda, Pretos/Pardos/Indígenas",
    "LB_Q": "Escola Pública, baixa renda, Quilombolas",
    "LB_PCD": "Escola Pública, baixa renda, Pessoa com Deficiência",
    "LI_EP": "Escola Pública, independente de renda",
    "LI_PPI": "Escola Pública, independente de renda, Pretos/Pardos/Indígenas",
    "LI_Q": "Escola Pública, independente de renda, Quilombolas",
    "LI_PCD": "Escola Pública, independente de renda, Pessoa com Deficiência",
    "L1": "Lei de Cotas antiga — Escola Pública, baixa renda",
    "L2": "Lei de Cotas antiga — Escola Pública, baixa renda, PPI",
    "L5": "Lei de Cotas antiga — Escola Pública, independente de renda",
    "L6": "Lei de Cotas antiga — Escola Pública, independente de renda, PPI",
    "L9": "Lei de Cotas antiga — Escola Pública, baixa renda, PcD",
    "L10": "Lei de Cotas antiga — Escola Pública, baixa renda, PPI e PcD",
    "L13": "Lei de Cotas antiga — Escola Pública, independente de renda, PcD",
    "L14": "Lei de Cotas antiga — Escola Pública, independente de renda, PPI e PcD",
}


def normalizar_sem_acento(texto: str) -> str:
    """Remove acentos e normaliza espaços em minúsculas."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", sem_acento).strip().lower()


def chave_curso_canonica(nome: str) -> str:
    """Normaliza grafias equivalentes de cursos (ex.: 'Física (Bacharelado)' == 'Física Bacharelado')."""
    base = normalizar_sem_acento(nome)
    base = re.sub(r"[()\-/]", " ", base)
    base = re.sub(r"\bpresencial\b", "", base)
    return re.sub(r"\s+", " ", base).strip()


def extrair_sigla_unidade(unidade_academica: str) -> tuple[str, str]:
    """Extrai sigla e nome da unidade acadêmica para a dimensão Snowflake."""
    limpa = unidade_academica.strip()
    if not limpa:
        return "NAO_INFORMADA", "Unidade Acadêmica não informada"
    if m := re.match(r"^([A-Z]{2,10})\s*[-–—]\s*(.+)$", limpa):
        return m.group(1).strip(), limpa
    sigla = re.sub(r"[^A-Z0-9]+", "_", limpa.upper()).strip("_")[:16] or "GERAL"
    return sigla, limpa


@dataclass(frozen=True)
class ResultadoBuscaOuro:
    """Resultado de busca híbrida na Camada Ouro (Constelação)."""

    chunk_id: str
    contexto: str
    slug: str
    tipo_conteudo: str
    titulo: str
    secao: str
    campus: str
    texto: str
    url_fonte: str
    score: float
    links_referenciados: tuple[str, ...] = ()
    ano_vigencia: int | None = None


@dataclass(frozen=True)
class NotaCorteConsulta:
    """Registro analítico retornado de fato_notas_corte + dimensões."""

    ano: int
    processo: str
    campus: str
    curso: str
    modalidade: str
    descricao_modalidade: str
    vagas: int | None
    candidatos: int | None
    relacao_cand_vaga: float | None
    nota_corte: float
