from pathlib import Path

import duckdb

from core.modelos import RegistroNotaCorte
from processamento.extrator_notas_corte import (
    _detectar_campus_linha,
    _extrair_mapa_colunas,
    _limpar_numero_br,
    eh_documento_notas_corte,
    gerar_chunks_resumo_notas_corte,
    salvar_notas_corte_parquet,
)


def test_limpar_numero_br_e_campus() -> None:
    assert _limpar_numero_br("782,33") == 782.33
    assert _limpar_numero_br("1.234,50") == 1234.50
    assert _limpar_numero_br("-") is None
    assert _detectar_campus_linha("CAMPUS POUSO ALEGRE") == "pouso_alegre"
    assert _detectar_campus_linha("POLOS UAB") == "ead"


def test_extrair_mapa_colunas_2026_e_2023() -> None:
    linha_sup = ["CURSO", "V", "C did t", "C V", "Nota de Corte", None]
    linha_inf = ["", "agas", "an aos", "x", "AC", "LB_EP"]
    mapa = _extrair_mapa_colunas(linha_inf, linha_sup)
    assert mapa == {"curso": 0, "vagas": 1, "candidatos": 2, "relacao": 3, "mod:AC": 4, "mod:LB_EP": 5}

    mapa_2023 = _extrair_mapa_colunas(["", "x", "AC", "L1"], ["CURSO", "C V", "Nota de Corte", None])
    assert mapa_2023 == {"curso": 0, "relacao": 1, "mod:AC": 2, "mod:L1": 3}


def test_eh_documento_notas_corte() -> None:
    assert eh_documento_notas_corte("69edfwut8deej7v", "") is True
    assert eh_documento_notas_corte("outro", "RELAÇÃO CANDIDATO/VAGA DO SISU - NOTA DE CORTE POR MODALIDADE") is True
    assert eh_documento_notas_corte("edital-49", "Edital de inscrição para o Seriado") is False


def test_salvar_parquet_e_gerar_chunks_resumo(tmp_path: Path) -> None:
    regs = [
        RegistroNotaCorte(
            ano=2026,
            processo="sisu",
            campus="itajuba",
            curso="Ciência da Computação",
            vagas=24,
            candidatos=286,
            relacao_cand_vaga=11.92,
            modalidade="AC",
            nota_corte=782.33,
            url_fonte="https://prg.unifei.edu.br/cops/candidato-vaga-nota-de-corte/",
            slug_origem="69edfwut8deej7v",
        ),
        RegistroNotaCorte(
            ano=2026,
            processo="sisu",
            campus="itajuba",
            curso="Ciência da Computação",
            vagas=24,
            candidatos=286,
            relacao_cand_vaga=11.92,
            modalidade="LB_EP",
            nota_corte=764.31,
            url_fonte="https://prg.unifei.edu.br/cops/candidato-vaga-nota-de-corte/",
            slug_origem="69edfwut8deej7v",
        ),
    ]
    parquet_path = tmp_path / "notas_corte.parquet"
    salvar_notas_corte_parquet(regs, parquet_path)
    assert parquet_path.exists()

    with duckdb.connect(":memory:") as conn:
        qtd, max_nota = conn.execute(
            "SELECT COUNT(*), MAX(nota_corte) FROM read_parquet(?)",
            [str(parquet_path)],
        ).fetchone()
    assert qtd == 2
    assert max_nota == 782.33

    chunks = gerar_chunks_resumo_notas_corte(regs)
    assert len(chunks) == 1
    assert "782.33" in chunks[0].texto
    assert chunks[0].ano_vigencia == 2026

    # Garante unicidade de chunk_id mesmo com grafias diferentes de curso em documentos distintos
    regs_dup = [
        *regs,
        RegistroNotaCorte(
            ano=2026,
            processo="sisu",
            campus="itajuba",
            curso="Ciência da Computação (Integral)",
            modalidade="AC",
            nota_corte=780.0,
            slug_origem="outro1234",
        ),
        RegistroNotaCorte(
            ano=2026,
            processo="sisu",
            campus="itajuba",
            curso="Ciência da Computação - Integral",
            modalidade="AC",
            nota_corte=780.0,
            slug_origem="outro1234",
        ),
    ]
    chunks_dup = gerar_chunks_resumo_notas_corte(regs_dup)
    assert len({c.chunk_id for c in chunks_dup}) == len(chunks_dup)
