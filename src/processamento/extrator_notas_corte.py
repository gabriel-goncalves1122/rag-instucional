from __future__ import annotations

from collections import defaultdict
import hashlib
from pathlib import Path
import re
import unicodedata

import duckdb
import pymupdf

from core.config import VERSAO_PARSER_DOCS
from core.modelos import ChunkPrata, RegistroNotaCorte

_MODALIDADES_RE = re.compile(r"\b(AC|LB_[A-Z]+|LI_[A-Z]+|L\d{1,2})\b")
_ANO_RE = re.compile(r"\b(20[1-3]\d)\b")

_SLUGS_NOTAS_CORTE_CONHECIDOS: dict[str, tuple[int, str]] = {
    "69edfwut8deej7v": (2026, "sisu"),
    "dxnrfheumrtldoq": (2025, "sisu"),
    "9qapm8ouhmeiuyz": (2024, "sisu"),
    "srr4shar8wiydxj": (2023, "sisu"),
}


def _normalizar_sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii").lower()


def _limpar_numero_br(valor: str | None) -> float | None:
    if not valor:
        return None
    limpo = re.sub(r"[^\d,.\-]", "", valor.strip())
    if not limpo or limpo in {"-", ".", ","}:
        return None
    if "," in limpo and "." in limpo:
        limpo = limpo.replace(".", "").replace(",", ".")
    elif "," in limpo:
        limpo = limpo.replace(",", ".")
    try:
        return float(limpo)
    except ValueError:
        return None


def _limpar_inteiro(valor: str | None) -> int | None:
    num = _limpar_numero_br(valor)
    return int(round(num)) if num is not None else None


def _detectar_campus_linha(texto: str) -> str | None:
    norm = _normalizar_sem_acento(texto)
    if "campus itajuba" in norm:
        return "itajuba"
    if "campus itabira" in norm:
        return "itabira"
    if "campus pouso alegre" in norm:
        return "pouso_alegre"
    if "polo" in norm or "uab" in norm or "ead" in norm or "distancia" in norm:
        return "ead"
    if "semipresencial" in norm:
        return "semipresencial"
    return None


def _detectar_ano_e_processo(texto: str, slug: str) -> tuple[int | None, str]:
    chave = slug.lower().strip()
    if chave in _SLUGS_NOTAS_CORTE_CONHECIDOS:
        return _SLUGS_NOTAS_CORTE_CONHECIDOS[chave]

    norm = _normalizar_sem_acento(f"{slug} {texto}")
    processo = "sisu"
    if "vestibular" in norm:
        processo = "vestibular"
    elif "seriado" in norm:
        processo = "seriado"

    m = _ANO_RE.search(norm)
    ano = int(m.group(1)) if m else None
    return ano, processo


def eh_documento_notas_corte(slug: str, texto_amostra: str) -> bool:
    """Identifica PDFs tabulares de Relação Candidato/Vaga e Nota de Corte."""
    if slug.lower().strip() in _SLUGS_NOTAS_CORTE_CONHECIDOS:
        return True
    norm = _normalizar_sem_acento(texto_amostra)
    return "nota de corte" in norm and ("candidato" in norm or "modalidade" in norm or "lb_ep" in norm)


def _extrair_mapa_colunas(linha_atual: list[str | None], linha_anterior: list[str | None] | None) -> dict[str, int] | None:
    """Identifica índices das colunas de curso, métricas e modalidades em cabeçalhos de tabela."""
    mapa: dict[str, int] = {}
    num_cols = len(linha_atual)
    for idx in range(num_cols):
        cel_atual = (linha_atual[idx] or "").strip()
        cel_ant = (linha_anterior[idx] or "").strip() if linha_anterior and idx < len(linha_anterior) else ""
        combinado_upper = f"{cel_ant} {cel_atual}".upper()
        combinado_norm = _normalizar_sem_acento(combinado_upper)

        if idx == 0 and "curso" in combinado_norm:
            mapa["curso"] = idx
        elif "vagas" in combinado_norm or "v agas" in combinado_norm:
            mapa["vagas"] = idx
        elif "candidato" in combinado_norm or "an aos" in combinado_norm or "did t" in combinado_norm:
            mapa["candidatos"] = idx
        elif "c x v" in combinado_norm or "c v" in combinado_norm or ("c" in combinado_norm and "v" in combinado_norm and idx <= 3):
            mapa["relacao"] = idx

        match_mod = _MODALIDADES_RE.search(cel_atual.upper())
        if match_mod:
            mapa[f"mod:{match_mod.group(1)}"] = idx

    tem_modalidades = any(k.startswith("mod:") for k in mapa)
    return mapa if tem_modalidades else None


def extrair_notas_corte_de_pdf(caminho: Path, slug: str, url_fonte: str = "") -> list[RegistroNotaCorte]:
    """Extrai linhas estruturadas de Notas de Corte e Candidato/Vaga usando PyMuPDF find_tables()."""
    registros: list[RegistroNotaCorte] = []
    with pymupdf.open(caminho) as doc:
        texto_completo = "\n".join(p.get_text("text") for p in doc)
        ano_doc, processo = _detectar_ano_e_processo(texto_completo, slug)
        campus_atual = "itajuba"

        for pagina in doc:
            ano_pag, _ = _detectar_ano_e_processo(pagina.get_text("text"), slug)
            ano_efetivo = ano_pag or ano_doc
            if ano_efetivo is None:
                continue

            for tabela in pagina.find_tables().tables:
                linhas = tabela.extract()
                mapa_colunas: dict[str, int] | None = None
                for i, linha in enumerate(linhas):
                    texto_linha = " ".join((c or "").strip() for c in linha if c)
                    if not texto_linha:
                        continue

                    campus_detectado = _detectar_campus_linha(texto_linha)
                    if campus_detectado and (not any((c or "").strip() for c in linha[1:])):
                        campus_atual = campus_detectado
                        continue

                    if m_ano := _ANO_RE.search(texto_linha):
                        if len(texto_linha) <= 10:
                            ano_efetivo = int(m_ano.group(1))
                            continue

                    linha_ant = linhas[i - 1] if i > 0 else None
                    novo_mapa = _extrair_mapa_colunas(linha, linha_ant)
                    if novo_mapa is not None:
                        mapa_colunas = novo_mapa
                        continue

                    if not mapa_colunas:
                        continue

                    idx_curso = mapa_colunas.get("curso", 0)
                    nome_curso = re.sub(r"\s+", " ", (linha[idx_curso] or "").strip())
                    if not nome_curso or _normalizar_sem_acento(nome_curso) in {"curso", "total"}:
                        continue

                    vagas = _limpar_inteiro(linha[mapa_colunas["vagas"]]) if "vagas" in mapa_colunas else None
                    candidatos = _limpar_inteiro(linha[mapa_colunas["candidatos"]]) if "candidatos" in mapa_colunas else None
                    relacao = _limpar_numero_br(linha[mapa_colunas["relacao"]]) if "relacao" in mapa_colunas else None

                    for chave, col_idx in mapa_colunas.items():
                        if not chave.startswith("mod:") or col_idx >= len(linha):
                            continue
                        nota = _limpar_numero_br(linha[col_idx])
                        if nota is None or nota <= 0:
                            continue
                        modalidade = chave.removeprefix("mod:")
                        registros.append(
                            RegistroNotaCorte(
                                ano=ano_efetivo,
                                processo=processo,
                                campus=campus_atual,
                                curso=nome_curso,
                                vagas=vagas,
                                candidatos=candidatos,
                                relacao_cand_vaga=relacao,
                                modalidade=modalidade,
                                nota_corte=round(nota, 2),
                                url_fonte=url_fonte,
                                slug_origem=slug,
                            )
                        )
    return registros


def gerar_chunks_resumo_notas_corte(registros: list[RegistroNotaCorte]) -> list[ChunkPrata]:
    """Gera chunks Markdown resumidos por curso/ano/campus para busca semântica na Ouro."""
    agrupado: dict[tuple[int, str, str, str, str], list[RegistroNotaCorte]] = defaultdict(list)
    for reg in registros:
        agrupado[(reg.ano, reg.processo, reg.campus, reg.slug_origem, reg.curso)].append(reg)

    chunks: list[ChunkPrata] = []
    ids_vistos: set[str] = set()
    for (ano, processo, campus, slug_origem, curso), itens in sorted(agrupado.items()):
        primeiro = itens[0]
        metricas = []
        if primeiro.vagas is not None:
            metricas.append(f"Vagas: {primeiro.vagas}")
        if primeiro.candidatos is not None:
            metricas.append(f"Inscritos: {primeiro.candidatos}")
        if primeiro.relacao_cand_vaga is not None:
            metricas.append(f"Candidato/vaga: {primeiro.relacao_cand_vaga:.2f}")

        notas_fmt = " | ".join(f"{item.modalidade}: {item.nota_corte:.2f}" for item in itens)
        cabecalho_metricas = f" ({', '.join(metricas)})" if metricas else ""
        texto = (
            f"Notas de Corte {processo.upper()} {ano} — {curso} (Campus {campus}){cabecalho_metricas}.\n"
            f"Modalidades: {notas_fmt}."
        )
        hash_texto = hashlib.sha256(texto.encode("utf-8")).hexdigest()
        slug_curso = re.sub(r"[^a-z0-9]+", "-", _normalizar_sem_acento(curso)).strip("-")[:36]
        chunk_id = f"cops_notas_corte__{processo}_{ano}_{campus}_{slug_curso}_{slug_origem[:8]}"
        if chunk_id in ids_vistos:
            chunk_id = f"{chunk_id}_{hash_texto[:6]}"
        ids_vistos.add(chunk_id)
        chunks.append(
            ChunkPrata(
                chunk_id=chunk_id,
                contexto="cops_arquivos",
                slug=primeiro.slug_origem,
                tipo_conteudo="tabela_notas_corte",
                titulo=f"Candidato/Vaga e Nota de Corte {ano} ({processo.upper()})",
                secao=f"{curso} — Campus {campus}",
                campus=campus,
                prioridade_fonte=0.90,
                texto=texto,
                url_fonte=primeiro.url_fonte or "https://prg.unifei.edu.br/cops/candidato-vaga-nota-de-corte/",
                links_referenciados=[],
                hash_conteudo=hash_texto,
                versao_parser=VERSAO_PARSER_DOCS,
                ano_vigencia=ano,
            )
        )
    return chunks


def salvar_notas_corte_parquet(registros: list[RegistroNotaCorte], destino: Path) -> None:
    """Persiste registros de notas de corte em Apache Parquet via DuckDB de forma atômica."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino_tmp = destino.with_suffix(".parquet.tmp")
    destino_tmp.unlink(missing_ok=True)

    with duckdb.connect(":memory:") as conn:
        conn.execute(
            """
            CREATE TABLE notas_corte_tmp (
                ano INTEGER NOT NULL,
                processo VARCHAR NOT NULL,
                campus VARCHAR NOT NULL,
                curso VARCHAR NOT NULL,
                vagas INTEGER,
                candidatos INTEGER,
                relacao_cand_vaga DOUBLE,
                modalidade VARCHAR NOT NULL,
                nota_corte DOUBLE NOT NULL,
                url_fonte VARCHAR NOT NULL,
                slug_origem VARCHAR NOT NULL
            )
            """
        )
        if registros:
            conn.executemany(
                "INSERT INTO notas_corte_tmp VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        r.ano,
                        r.processo,
                        r.campus,
                        r.curso,
                        r.vagas,
                        r.candidatos,
                        r.relacao_cand_vaga,
                        r.modalidade,
                        r.nota_corte,
                        r.url_fonte,
                        r.slug_origem,
                    )
                    for r in registros
                ],
            )
        caminho_sql = str(destino_tmp).replace("'", "''")
        conn.execute(f"COPY notas_corte_tmp TO '{caminho_sql}' (FORMAT PARQUET, COMPRESSION ZSTD)")

    destino_tmp.replace(destino)
