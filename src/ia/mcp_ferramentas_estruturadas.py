from __future__ import annotations

import re

from core.modelos import CursoEstruturado
from indexacao.repositorio_duckdb import NotaCorteConsulta, ResultadoBuscaOuro

def _curso_para_trecho(curso: CursoEstruturado) -> ResultadoBuscaOuro:
    texto = (
        f"Curso: {curso.nome} | Campus: {curso.campus}\n"
        f"Unidade AcadÃªmica: {curso.unidade_academica}\n"
        f"Coordenador(a): {curso.coordenador}\n"
        f"DuraÃ§Ã£o: {curso.duracao} | Turno: {curso.turno}\n"
        f"E-mail: {curso.email}\n"
        f"Links: [PÃ¡gina do Curso]({curso.url_curso}) | "
        f"[Projeto PedagÃ³gico (PPC) no SIGAA]({curso.url_ppc_sigaa}) | "
        f"[e-MEC]({curso.url_emec})"
    )
    return ResultadoBuscaOuro(
        chunk_id=f"curso_estruturado__{curso.slug}",
        contexto="cursos_estruturados",
        slug=curso.slug,
        tipo_conteudo="curso_estruturado",
        titulo=f"{curso.nome} ({curso.campus})",
        secao="Dados Oficiais do Curso",
        campus=curso.campus,
        texto=texto,
        url_fonte=str(curso.url_curso),
        score=1.0,
    )


_TERMOS_NOTAS_CORTE = (
    "nota de corte",
    "notas de corte",
    "concorrencia",
    "concorrÃªncia",
    "candidato por vaga",
    "candidato/vaga",
    "c x v",
)


_DESCRICAO_COTAS: dict[str, str] = {
    "AC": "Ampla Concorrência",
    "LB_EP": "Escola Pública + Renda <= 1 SM",
    "LI_EP": "Escola Pública (independente de renda)",
    "LB_PPI": "Escola Pública + Renda <= 1 SM + PPI",
    "LI_PPI": "Escola Pública + PPI (independente de renda)",
    "LB_PCD": "Escola Pública + Renda <= 1 SM + PcD",
    "LI_PCD": "Escola Pública + PcD (independente de renda)",
    "LB_Q": "Escola Pública + Renda <= 1 SM + Quilombola",
    "LI_Q": "Escola Pública + Quilombola (independente de renda)",
}


def _formatar_notas_corte_para_trecho(
    notas: list[NotaCorteConsulta],
    nome_curso: str,
) -> ResultadoBuscaOuro:
    por_ano_campus: dict[tuple[int, str, str], list[NotaCorteConsulta]] = {}
    for n in notas:
        por_ano_campus.setdefault((n.ano, n.processo, n.campus), []).append(n)

    linhas: list[str] = []
    for (ano, processo, camp), itens in sorted(por_ano_campus.items(), reverse=True)[:2]:
        p = itens[0]
        cab = f"{processo.upper()} {ano} — {p.curso} ({camp})"
        if p.vagas is not None and p.candidatos is not None and p.relacao_cand_vaga is not None:
            cab += f" | {p.vagas} vagas, {p.candidatos} inscritos ({p.relacao_cand_vaga:.2f} cand/vaga)"
        mods = " | ".join(
            f"{i.modalidade}={i.nota_corte:.2f}"
            + (f" ({_DESCRICAO_COTAS[i.modalidade]})" if i.modalidade in _DESCRICAO_COTAS else "")
            for i in itens
        )
        linhas.append(f"{cab}: {mods}")

    return ResultadoBuscaOuro(
        chunk_id="fato_notas_corte__sql",
        contexto="cops_arquivos",
        slug="candidato-vaga-nota-de-corte",
        tipo_conteudo="fato_notas_corte",
        titulo=f"Notas de Corte Oficiais â€” {nome_curso}",
        secao="Consulta AnalÃ­tica (SISU)",
        campus=notas[0].campus,
        texto="\n".join(linhas),
        url_fonte="https://prg.unifei.edu.br/cops/candidato-vaga-nota-de-corte/",
        score=1.05,
    )


_RE_ANO_CONSULTA = re.compile(r"\b(20[1-3]\d)\b")
_RE_MODALIDADE_CONSULTA = re.compile(r"\b(AC|LB_EP|LB_PPI|LB_Q|LB_PCD|LI_EP|LI_PPI|LI_Q|LI_PCD|L\d{1,2})\b", re.I)


def _extrair_filtros_nota_corte(pergunta: str) -> tuple[int | None, str | None]:
    m_ano = _RE_ANO_CONSULTA.search(pergunta)
    ano = int(m_ano.group(1)) if m_ano else None
    m_mod = _RE_MODALIDADE_CONSULTA.search(pergunta)
    if m_mod:
        modalidade = m_mod.group(1).upper()
    elif "ampla concorrencia" in pergunta.lower() or "ampla concorrÃªncia" in pergunta.lower():
        modalidade = "AC"
    else:
        modalidade = None
    return ano, modalidade


_TERMOS_RANKING_NOTAS = (
    "mais concorrido",
    "mais concorridos",
    "maior nota",
    "maiores notas",
    "menor nota",
    "menores notas",
    "menos concorrido",
    "ranking",
)
_RE_LISTA_CURSOS = re.compile(
    r"\b(?:quais\s+(?:sao\s+|sÃ£o\s+)?(?:os\s+)?cursos|lista\s+de\s+cursos|cursos\b.*\b(?:area|Ã¡rea|computacao|computaÃ§Ã£o|engenharia|oferecem|existem|ofertados|oferecidos|tem))\b",
    re.I,
)
_AREAS_CURSOS = (
    "computacao", "computaÃ§Ã£o", "engenharia", "licenciatura",
    "administracao", "administraÃ§Ã£o", "fisica", "fÃ­sica",
    "matematica", "matemÃ¡tica", "quimica", "quÃ­mica", "software",
)


def _extrair_area_cursos(pergunta: str) -> str | None:
    lower = pergunta.lower()
    for area in _AREAS_CURSOS:
        if area in lower:
            return area
    return None


def _formatar_ranking_para_trecho(
    notas: list[NotaCorteConsulta],
    titulo_ranking: str,
) -> ResultadoBuscaOuro:
    linhas = [
        f"- {n.curso} ({n.campus}) | {n.processo.upper()} {n.ano} | {n.modalidade}: {n.nota_corte:.2f}"
        + (f" | {n.relacao_cand_vaga:.2f} cand/vaga" if n.relacao_cand_vaga is not None else "")
        for n in notas
    ]
    return ResultadoBuscaOuro(
        chunk_id="fato_notas_corte__ranking",
        contexto="cops_arquivos",
        slug="candidato-vaga-nota-de-corte",
        tipo_conteudo="fato_notas_corte",
        titulo=titulo_ranking,
        secao="Ranking AnalÃ­tico (SISU)",
        campus=notas[0].campus,
        texto="\n".join(linhas),
        url_fonte="https://prg.unifei.edu.br/cops/candidato-vaga-nota-de-corte/",
        score=1.08,
    )


def _formatar_lista_cursos_para_trecho(
    cursos: list[CursoEstruturado],
    campus: str | None,
) -> ResultadoBuscaOuro:
    linhas = [
        f"- {c.nome} ({c.campus}, {c.turno or 'Turno nÃ£o informado'}, {c.duracao or 'DuraÃ§Ã£o nÃ£o informada'}) â€” [PÃ¡gina]({c.url_curso})"
        for c in cursos[:25]
    ]
    if len(cursos) > 25:
        linhas.append(f"... e mais {len(cursos) - 25} cursos.")
    esc = f"Campus {campus}" if campus else "Todos os campi"
    return ResultadoBuscaOuro(
        chunk_id=f"dim_cursos__lista_{campus or 'geral'}",
        contexto="cursos_estruturados",
        slug="cursos",
        tipo_conteudo="lista_cursos",
        titulo=f"Cursos de GraduaÃ§Ã£o da UNIFEI ({esc})",
        secao=f"Total listado: {len(cursos)} cursos",
        campus=campus or "geral",
        texto="\n".join(linhas),
        url_fonte="https://prg.unifei.edu.br/cursos/",
        score=1.06,
    )


