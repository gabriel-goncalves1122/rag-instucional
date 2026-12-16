import hashlib
from io import BytesIO
import json
import logging
from pathlib import Path
import time

from docx import Document
import duckdb
import numpy as np
from PIL import Image
import pymupdf
import pymupdf4llm
from rapidocr_onnxruntime import RapidOCR

from core.config import VERSAO_PARSER_DOCS
from core.modelos import ChunkPrata, MetadadosBronze, RegistroNotaCorte
from ingestao.comum.escritor_bronze import carregar_proveniencia, escrever_atomico_texto
from processamento.extrator_notas_corte import (
    eh_documento_notas_corte,
    extrair_notas_corte_de_pdf,
    gerar_chunks_resumo_notas_corte,
    salvar_notas_corte_parquet,
)
from processamento.limpeza_documentos import (
    detectar_formato_por_magic_bytes,
    eh_conteudo_valido,
    extrair_ano_vigencia,
    limpar_texto_documento,
    remover_cabecalhos_rodapes_repetidos,
    resolver_titulo_documento,
    segmentar_por_estrutura_normativa,
)
from processamento.limpeza_html import (
    extrair_texto_principal,
    inferir_campus,
    inferir_prioridade_fonte,
)

logger = logging.getLogger(__name__)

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


def _extrair_paginas_pdf_texto(caminho: Path) -> list[str]:
    paginas: list[str] = []
    with pymupdf.open(caminho) as doc:
        for pagina in doc:
            paginas.append(pagina.get_text("text"))
    return paginas


def _extrair_paginas_pdf_markdown(caminho: Path) -> list[str]:
    try:
        paginas_md = pymupdf4llm.to_markdown(str(caminho), page_chunks=True, use_ocr=False)
        if isinstance(paginas_md, list):
            return [str(p.get("text", "")) for p in paginas_md]
    except Exception as exc:
        logger.debug("[prata:docs] Fallback para get_text em %s: %s", caminho.name, exc)
    return _extrair_paginas_pdf_texto(caminho)


def _extrair_paginas_pdf_ocr(caminho: Path, motor: RapidOCR, max_paginas: int = 20) -> list[str]:
    """Aplica OCR página a página em PDFs escaneados usando PyMuPDF + RapidOCR."""
    paginas: list[str] = []
    with pymupdf.open(caminho) as doc:
        for idx, pagina in enumerate(doc):
            if idx >= max_paginas:
                logger.warning("[prata:docs] OCR limitado às primeiras %d páginas de %s", max_paginas, caminho.name)
                break
            pix = pagina.get_pixmap(dpi=150)
            img = Image.open(BytesIO(pix.tobytes("png"))).convert("RGB")
            img.thumbnail((1400, 1400))
            resultado, _ = motor(np.array(img))
            linhas = [item[1].strip() for item in (resultado or []) if len(item) >= 2 and item[1].strip()]
            paginas.append("\n".join(linhas))
    return paginas


def _extrair_texto_docx(caminho: Path) -> str:
    doc = Document(str(caminho))
    partes = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    for tabela in doc.tables:
        for linha in tabela.rows:
            celulas = [c.text.strip() for c in linha.cells if c.text.strip()]
            if celulas:
                partes.append(" | ".join(celulas))
    return "\n".join(partes)


def _gravar_jsonl_atomico(destino: Path, chunks: list[ChunkPrata]) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    conteudo = "\n".join(chunk.model_dump_json() for chunk in chunks)
    if conteudo:
        conteudo += "\n"
    escrever_atomico_texto(destino, conteudo)


def _adicionar_chunk_se_valido(
    destino_lista: list[ChunkPrata],
    hashes_vistos: set[str],
    *,
    chunk_id: str,
    contexto: str,
    slug: str,
    tipo_conteudo: str,
    titulo: str,
    secao: str,
    trecho: str,
    url_fonte: str,
    links: list[str],
    ano_vigencia: int | None = None,
) -> bool:
    if not eh_conteudo_valido(trecho):
        return False
    hash_texto = hashlib.sha256(trecho.encode("utf-8")).hexdigest()
    if hash_texto in hashes_vistos:
        return False
    hashes_vistos.add(hash_texto)
    destino_lista.append(
        ChunkPrata(
            chunk_id=chunk_id,
            contexto=contexto,
            slug=slug,
            tipo_conteudo=tipo_conteudo,
            titulo=titulo,
            secao=secao,
            campus=inferir_campus(slug, titulo, contexto),
            prioridade_fonte=inferir_prioridade_fonte(contexto, tipo_conteudo, slug),
            texto=trecho,
            url_fonte=url_fonte,
            links_referenciados=links,
            hash_conteudo=hash_texto,
            versao_parser=VERSAO_PARSER_DOCS,
            ano_vigencia=ano_vigencia,
        )
    )
    return True


def _segmentar_e_adicionar(
    grupo: list[ChunkPrata],
    hashes: set[str],
    meta: MetadadosBronze,
    *,
    texto: str,
    tipo_conteudo: str,
    prefixo_id: str,
    links: list[str],
) -> tuple[int, int]:
    titulo = resolver_titulo_documento(meta.slug, texto)
    ano_vigencia = extrair_ano_vigencia(meta.slug, titulo, texto)
    adicionados = 0
    descartados = 0
    for idx, (secao, trecho) in enumerate(
        segmentar_por_estrutura_normativa(texto, secao_inicial=titulo),
        start=1,
    ):
        ok = _adicionar_chunk_se_valido(
            grupo,
            hashes,
            chunk_id=f"{meta.contexto}__{meta.slug}__{prefixo_id}_{idx:03d}",
            contexto=meta.contexto,
            slug=meta.slug,
            tipo_conteudo=tipo_conteudo,
            titulo=titulo,
            secao=secao,
            trecho=trecho,
            url_fonte=str(meta.url),
            links=links,
            ano_vigencia=ano_vigencia,
        )
        if ok:
            adicionados += 1
        else:
            descartados += 1
    return adicionados, descartados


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


def _processar_pdf(
    caminho: Path,
    meta: MetadadosBronze,
    grupo: list[ChunkPrata],
    hashes: set[str],
    motor_ocr: RapidOCR | None,
) -> tuple[bool, int, list[RegistroNotaCorte], RapidOCR | None, bool]:
    """Processa um PDF (Notas de Corte, texto nativo, Markdown ou OCR). Retorna (ok, descartados, notas, motor_ocr, sem_texto)."""
    paginas_brutas = _extrair_paginas_pdf_texto(caminho)
    amostra_texto = "\n".join(paginas_brutas[:2])

    if eh_documento_notas_corte(meta.slug, amostra_texto):
        notas_pdf = extrair_notas_corte_de_pdf(caminho, meta.slug, url_fonte=str(meta.url))
        if notas_pdf:
            logger.info("[prata:notas_corte] %d registros tabulares extraídos de %s", len(notas_pdf), caminho.name)
            return True, 0, notas_pdf, motor_ocr, False

    if meta.contexto == "institucional_arquivos" and any(p.strip() for p in paginas_brutas):
        paginas_brutas = _extrair_paginas_pdf_markdown(caminho)

    paginas_limpas = [limpar_texto_documento(p) for p in remover_cabecalhos_rodapes_repetidos(paginas_brutas)]
    if not any(paginas_limpas):
        if meta.contexto != "cursos_arquivos":
            logger.info("[prata:docs] Aplicando OCR em PDF escaneado (%s): %s", meta.contexto, caminho.name)
            motor_ocr = motor_ocr or RapidOCR()
            paginas_ocr = _extrair_paginas_pdf_ocr(caminho, motor_ocr)
            paginas_limpas = [limpar_texto_documento(p) for p in remover_cabecalhos_rodapes_repetidos(paginas_ocr)]
        if not any(paginas_limpas):
            return False, 0, [], motor_ocr, True

    texto_doc = "\n".join(p for p in paginas_limpas if p)
    _, desc = _segmentar_e_adicionar(
        grupo, hashes, meta, texto=texto_doc, tipo_conteudo="documento_pdf", prefixo_id="n", links=[]
    )
    return True, desc, [], motor_ocr, False


def processar_documentos_para_prata(diretorio_bronze: Path, diretorio_prata: Path) -> list[ChunkPrata]:
    """Processa documentos da Bronze para a Prata com cache incremental por SHA-256."""
    inicio = time.perf_counter()
    registros = _carregar_registros_arquivos_bronze(diretorio_bronze)

    manifesto_path = diretorio_prata / ".manifesto_documentos.json"
    manifesto_ant, chunks_cache, notas_cache = _carregar_cache_prata(diretorio_prata, manifesto_path)
    novo_manifesto: dict[str, dict[str, str]] = {}

    chunks_por_grupo: dict[str, list[ChunkPrata]] = {ctx: [] for ctx in _DESTINOS_POR_CONTEXTO}
    hashes_por_grupo: dict[str, set[str]] = {ctx: set() for ctx in _DESTINOS_POR_CONTEXTO}
    registros_notas_corte: list[RegistroNotaCorte] = []
    pdfs_sem_texto: list[str] = []
    docs_legados: list[str] = []
    motor_ocr: RapidOCR | None = None
    extraidos = 0
    reaproveitados = 0
    descartados = 0

    for meta in registros:
        if meta.contexto not in chunks_por_grupo:
            continue
        caminho = Path(meta.caminho_html)
        if not caminho.exists():
            continue

        chave_doc = f"{meta.contexto}__{meta.slug}"
        assinatura = {"sha256": meta.sha256, "versao_parser": VERSAO_PARSER_DOCS}
        grupo = chunks_por_grupo[meta.contexto]
        hashes = hashes_por_grupo[meta.contexto]

        if manifesto_ant.get(chave_doc) == assinatura:
            chunks_ant = chunks_cache.get((meta.contexto, meta.slug), [])
            notas_ant = notas_cache.get(meta.slug, []) if meta.contexto == "cops_arquivos" else []
            if chunks_ant or notas_ant:
                for c in chunks_ant:
                    if c.hash_conteudo not in hashes:
                        hashes.add(c.hash_conteudo)
                        grupo.append(c)
                registros_notas_corte.extend(notas_ant)
                novo_manifesto[chave_doc] = assinatura
                reaproveitados += 1
                extraidos += 1
                continue

        formato = detectar_formato_por_magic_bytes(caminho.read_bytes()[:32], caminho.suffix)
        if formato == "doc_legado":
            docs_legados.append(caminho.name)
            continue

        if formato == "pdf":
            ok, desc, notas_pdf, motor_ocr, sem_texto = _processar_pdf(caminho, meta, grupo, hashes, motor_ocr)
            if sem_texto:
                pdfs_sem_texto.append(caminho.name)
                continue
            if ok:
                extraidos += 1
                descartados += desc
                registros_notas_corte.extend(notas_pdf)
                novo_manifesto[chave_doc] = assinatura

        elif formato == "docx":
            texto = limpar_texto_documento(_extrair_texto_docx(caminho))
            if not texto:
                continue
            extraidos += 1
            _, desc = _segmentar_e_adicionar(
                grupo, hashes, meta, texto=texto, tipo_conteudo="documento_docx", prefixo_id="p", links=[]
            )
            descartados += desc
            novo_manifesto[chave_doc] = assinatura

        elif formato == "html":
            texto, links = extrair_texto_principal(caminho.read_text(encoding="utf-8", errors="ignore"))
            if not texto:
                continue
            extraidos += 1
            _, desc = _segmentar_e_adicionar(
                grupo, hashes, meta, texto=texto, tipo_conteudo="documento_html", prefixo_id="p", links=links
            )
            descartados += desc
            novo_manifesto[chave_doc] = assinatura

    if registros_notas_corte:
        destino_parquet = diretorio_prata / "cops" / "notas_corte.parquet"
        salvar_notas_corte_parquet(registros_notas_corte, destino_parquet)
        for chunk_resumo in gerar_chunks_resumo_notas_corte(registros_notas_corte):
            if chunk_resumo.hash_conteudo not in hashes_por_grupo["cops_arquivos"]:
                hashes_por_grupo["cops_arquivos"].add(chunk_resumo.hash_conteudo)
                chunks_por_grupo["cops_arquivos"].append(chunk_resumo)

    todos_chunks: list[ChunkPrata] = []
    for ctx, (pasta, nome_arquivo) in _DESTINOS_POR_CONTEXTO.items():
        destino = diretorio_prata / pasta / nome_arquivo
        lista = chunks_por_grupo[ctx]
        _gravar_jsonl_atomico(destino, lista)
        todos_chunks.extend(lista)
        logger.info("[prata:%s] %d chunks -> %s", pasta, len(lista), destino)

    escrever_atomico_texto(manifesto_path, json.dumps(novo_manifesto, ensure_ascii=False, indent=2))
    if pdfs_sem_texto:
        logger.warning("[prata:docs] %d PDFs sem texto (escaneados/imagem)", len(pdfs_sem_texto))
    if docs_legados:
        logger.warning("[prata:docs] %d arquivos .doc legados ignorados", len(docs_legados))

    logger.info(
        "[prata:docs] %d/%d documentos (%d em cache) -> %d chunks válidos (%d descartados) em %.2fs",
        extraidos,
        len(registros),
        reaproveitados,
        len(todos_chunks),
        descartados,
        time.perf_counter() - inicio,
    )
    return todos_chunks
