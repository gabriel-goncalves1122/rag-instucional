import json
from pathlib import Path

import duckdb

from core.modelos import ChunkPrata, MetadadosBronze, RegistroNotaCorte
from ingestao.comum.escritor_bronze import carregar_proveniencia, escrever_atomico_texto

_DESTINOS_POR_CONTEXTO: dict[str, tuple[str, str]] = {
    "documentos_arquivos": ("normas", "chunks_normas.jsonl"),
    "cops_arquivos": ("editais", "chunks_editais.jsonl"),
    "servicos_arquivos": ("servicos", "chunks_servicos.jsonl"),
    "institucional_arquivos": ("calendarios", "chunks_calendarios.jsonl"),
    "cursos_arquivos": ("atos_cursos", "chunks_atos_cursos.jsonl"),
}


def _carregar_registros_arquivos_bronze(diretorio_bronze: Path) -> list[MetadadosBronze]:
    registros: list[MetadadosBronze] = []
    for prov_file in sorted(diretorio_bronze.rglob("*_arquivos__proveniencia.json")):
        itens = carregar_proveniencia(prov_file)
        ultimos = {item.slug: item for item in itens}
        registros.extend(ultimos.values())
    return registros


def _gravar_jsonl_atomico(destino: Path, chunks: list[ChunkPrata]) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    conteudo = "\n".join(chunk.model_dump_json() for chunk in chunks)
    if conteudo:
        conteudo += "\n"
    escrever_atomico_texto(destino, conteudo)


def _carregar_cache_prata(
    diretorio_prata: Path,
    manifesto_path: Path,
) -> tuple[dict[str, dict[str, str]], dict[tuple[str, str], list[ChunkPrata]], dict[str, list[RegistroNotaCorte]]]:
    if not manifesto_path.exists():
        return {}, {}, {}
    try:
        manifesto = json.loads(manifesto_path.read_text(encoding="utf-8"))
        chunks_cache: dict[tuple[str, str], list[ChunkPrata]] = {}
        for ctx, (pasta, nome_arq) in _DESTINOS_POR_CONTEXTO.items():
            arq = diretorio_prata / pasta / nome_arq
            if not arq.exists():
                return {}, {}, {}
            for linha in arq.read_text(encoding="utf-8").splitlines():
                if not linha.strip():
                    continue
                chunk = ChunkPrata.model_validate_json(linha)
                if chunk.tipo_conteudo != "tabela_notas_corte":
                    chunks_cache.setdefault((ctx, chunk.slug), []).append(chunk)

        notas_cache: dict[str, list[RegistroNotaCorte]] = {}
        parquet_notas = diretorio_prata / "cops" / "notas_corte.parquet"
        if parquet_notas.exists():
            with duckdb.connect(":memory:") as conn:
                rows = conn.execute(
                    """
                    SELECT ano, processo, campus, curso, vagas, candidatos,
                           relacao_cand_vaga, modalidade, nota_corte, url_fonte, slug_origem
                    FROM read_parquet(?)
                    """,
                    [str(parquet_notas)],
                ).fetchall()
            for r in rows:
                reg = RegistroNotaCorte(
                    ano=r[0],
                    processo=r[1],
                    campus=r[2],
                    curso=r[3],
                    vagas=r[4],
                    candidatos=r[5],
                    relacao_cand_vaga=r[6],
                    modalidade=r[7],
                    nota_corte=r[8],
                    url_fonte=r[9],
                    slug_origem=r[10],
                )
                notas_cache.setdefault(reg.slug_origem, []).append(reg)
        return manifesto, chunks_cache, notas_cache
    except Exception:
        return {}, {}, {}
