import hashlib
from io import BytesIO
import logging
from pathlib import Path
import time

from docx import Document
import numpy as np
from PIL import Image
import pymupdf
from rapidocr_onnxruntime import RapidOCR

from core.config import VERSAO_PARSER_DOCS
from ingestao.comum.escritor_bronze import carregar_proveniencia, escrever_atomico_texto
from core.modelos import ChunkPrata, MetadadosBronze
from processamento.limpeza_documentos import (
    detectar_formato_por_magic_bytes,
    eh_conteudo_valido,
    limpar_texto_documento,
    remover_cabecalhos_rodapes_repetidos,
    resolver_titulo_documento,
)
from processamento.limpeza_html import (
    extrair_texto_principal,
    inferir_campus,
    inferir_prioridade_fonte,
    segmentar_texto,
)

logger = logging.getLogger(__name__)

_DESTINOS_POR_CONTEXTO: dict[str, tuple[str, str]] = {
    "documentos_arquivos": ("normas", "chunks_normas.jsonl"),
    "cops_arquivos": ("editais", "chunks_editais.jsonl"),
    "servicos_arquivos": ("servicos", "chunks_servicos.jsonl"),
    "cursos_arquivos": ("atos_cursos", "chunks_atos_cursos.jsonl"),
}


def _carregar_registros_arquivos_bronze(diretorio_bronze: Path) -> list[MetadadosBronze]:
    registros: list[MetadadosBronze] = []
    for prov_file in sorted(diretorio_bronze.rglob("*_arquivos__proveniencia.json")):
        itens = carregar_proveniencia(prov_file)
        ultimos = {item.slug: item for item in itens}
        registros.extend(ultimos.values())
    return registros


def _extrair_paginas_pdf(caminho: Path) -> list[str]:
    paginas: list[str] = []
    with pymupdf.open(caminho) as doc:
        for pagina in doc:
            paginas.append(pagina.get_text("text"))
    return paginas


def _extrair_paginas_pdf_ocr(caminho: Path, motor: RapidOCR) -> list[str]:
    """Aplica OCR página a página em PDFs escaneados usando PyMuPDF + RapidOCR."""
    paginas: list[str] = []
    with pymupdf.open(caminho) as doc:
        for pagina in doc:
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
            prioridade_fonte=inferir_prioridade_fonte(contexto, tipo_conteudo),
            texto=trecho,
            url_fonte=url_fonte,
            links_referenciados=links,
            hash_conteudo=hash_texto,
            versao_parser=VERSAO_PARSER_DOCS,
        )
    )
    return True


def processar_documentos_para_prata(diretorio_bronze: Path, diretorio_prata: Path) -> list[ChunkPrata]:
    """Processa documentos da Bronze separando por domínio (normas, editais, servicos, atos_cursos)."""
    inicio = time.perf_counter()
    registros = _carregar_registros_arquivos_bronze(diretorio_bronze)

    chunks_por_grupo: dict[str, list[ChunkPrata]] = {ctx: [] for ctx in _DESTINOS_POR_CONTEXTO}
    hashes_por_grupo: dict[str, set[str]] = {ctx: set() for ctx in _DESTINOS_POR_CONTEXTO}
    pdfs_sem_texto: list[str] = []
    docs_legados: list[str] = []
    motor_ocr: RapidOCR | None = None
    extraidos = 0
    descartados = 0

    for meta in registros:
        if meta.contexto not in chunks_por_grupo:
            continue
        caminho = Path(meta.caminho_html)
        if not caminho.exists():
            continue

        cabecalho = caminho.read_bytes()[:32]
        formato = detectar_formato_por_magic_bytes(cabecalho, caminho.suffix)

        if formato == "doc_legado":
            docs_legados.append(caminho.name)
            continue

        titulo = resolver_titulo_documento(meta.slug)
        grupo = chunks_por_grupo[meta.contexto]
        hashes = hashes_por_grupo[meta.contexto]

        if formato == "pdf":
            paginas_brutas = _extrair_paginas_pdf(caminho)
            paginas_limpas = [limpar_texto_documento(p) for p in remover_cabecalhos_rodapes_repetidos(paginas_brutas)]
            if not any(paginas_limpas):
                if meta.contexto == "cops_arquivos":
                    logger.info("[prata:docs] Aplicando OCR em edital/portaria escaneada: %s", caminho.name)
                    motor_ocr = motor_ocr or RapidOCR()
                    paginas_ocr = _extrair_paginas_pdf_ocr(caminho, motor_ocr)
                    paginas_limpas = [limpar_texto_documento(p) for p in remover_cabecalhos_rodapes_repetidos(paginas_ocr)]
                if not any(paginas_limpas):
                    pdfs_sem_texto.append(caminho.name)
                    continue
            extraidos += 1
            for num_pag, texto_pag in enumerate(paginas_limpas, start=1):
                if not texto_pag:
                    continue
                for idx, trecho in enumerate(segmentar_texto(texto_pag), start=1):
                    adicionou = _adicionar_chunk_se_valido(
                        grupo,
                        hashes,
                        chunk_id=f"{meta.contexto}__{meta.slug}__pag_{num_pag:03d}_{idx:02d}",
                        contexto=meta.contexto,
                        slug=meta.slug,
                        tipo_conteudo="documento_pdf",
                        titulo=titulo,
                        secao=f"Página {num_pag}",
                        trecho=trecho,
                        url_fonte=str(meta.url),
                        links=[],
                    )
                    if not adicionou:
                        descartados += 1

        elif formato == "docx":
            texto = limpar_texto_documento(_extrair_texto_docx(caminho))
            if not texto:
                continue
            extraidos += 1
            for idx, trecho in enumerate(segmentar_texto(texto), start=1):
                adicionou = _adicionar_chunk_se_valido(
                    grupo,
                    hashes,
                    chunk_id=f"{meta.contexto}__{meta.slug}__p_{idx:03d}",
                    contexto=meta.contexto,
                    slug=meta.slug,
                    tipo_conteudo="documento_docx",
                    titulo=titulo,
                    secao=f"Parte {idx}",
                    trecho=trecho,
                    url_fonte=str(meta.url),
                    links=[],
                )
                if not adicionou:
                    descartados += 1

        elif formato == "html":
            html = caminho.read_text(encoding="utf-8", errors="ignore")
            texto, links = extrair_texto_principal(html)
            if not texto:
                continue
            for idx, trecho in enumerate(segmentar_texto(texto), start=1):
                adicionou = _adicionar_chunk_se_valido(
                    grupo,
                    hashes,
                    chunk_id=f"{meta.contexto}__{meta.slug}__p_{idx:03d}",
                    contexto=meta.contexto,
                    slug=meta.slug,
                    tipo_conteudo="documento_html",
                    titulo=titulo,
                    secao=f"Parte {idx}",
                    trecho=trecho,
                    url_fonte=str(meta.url),
                    links=links,
                )
                if not adicionou:
                    descartados += 1

    todos_chunks: list[ChunkPrata] = []
    for ctx, (pasta, nome_arquivo) in _DESTINOS_POR_CONTEXTO.items():
        destino = diretorio_prata / pasta / nome_arquivo
        lista = chunks_por_grupo[ctx]
        _gravar_jsonl_atomico(destino, lista)
        todos_chunks.extend(lista)
        logger.info("[prata:%s] %d chunks -> %s", pasta, len(lista), destino)

    if pdfs_sem_texto:
        logger.warning("[prata:docs] %d PDFs sem texto (escaneados/imagem)", len(pdfs_sem_texto))
    if docs_legados:
        logger.warning("[prata:docs] %d arquivos .doc legados ignorados", len(docs_legados))

    logger.info(
        "[prata:docs] %d/%d documentos extraídos -> %d chunks válidos (%d duplicados/ruído descartados) em %.2fs",
        extraidos,
        len(registros),
        len(todos_chunks),
        descartados,
        time.perf_counter() - inicio,
    )
    return todos_chunks
