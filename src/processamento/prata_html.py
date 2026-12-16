import hashlib
import logging
from pathlib import Path
import time

from bs4 import BeautifulSoup

from core.config import VERSAO_PARSER_HTML
from ingestao.comum.escritor_bronze import carregar_proveniencia, escrever_atomico_texto
from core.modelos import ChunkPrata, MetadadosBronze
from processamento.limpeza_documentos import extrair_ano_vigencia
from processamento.limpeza_html import (
    extrair_acordeoes_elementor,
    extrair_texto_principal,
    extrair_titulo_pagina,
    inferir_campus,
    inferir_prioridade_fonte,
    segmentar_por_secoes,
)

logger = logging.getLogger(__name__)


def _hash_texto(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _gravar_jsonl_atomico(destino: Path, chunks: list[ChunkPrata]) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    conteudo = "\n".join(chunk.model_dump_json() for chunk in chunks)
    if conteudo:
        conteudo += "\n"
    escrever_atomico_texto(destino, conteudo)


def _carregar_registros_html_bronze(diretorio_contexto: Path) -> list[MetadadosBronze]:
    registros: list[MetadadosBronze] = []
    for prov_file in sorted(diretorio_contexto.glob("*__proveniencia.json")):
        if prov_file.name.endswith("_arquivos__proveniencia.json"):
            continue
        itens = carregar_proveniencia(prov_file)
        ultimos = {item.slug: item for item in itens}
        registros.extend(ultimos.values())
    return registros


def processar_faqs_para_prata(diretorio_bronze: Path, diretorio_prata: Path) -> list[ChunkPrata]:
    """Extrai Q&As de acordeões Elementor das FAQs (e FAQ do Vestibular) para JSONL na Prata."""
    inicio = time.perf_counter()
    registros = [
        *_carregar_registros_html_bronze(diretorio_bronze / "faqs"),
        *[
            r
            for r in _carregar_registros_html_bronze(diretorio_bronze / "cops")
            if r.slug == "vestibular-2027"
        ],
    ]

    chunks: list[ChunkPrata] = []
    hashes_vistos: set[str] = set()
    for meta in registros:
        caminho = Path(meta.caminho_html)
        if not caminho.exists():
            continue
        html = caminho.read_text(encoding="utf-8", errors="ignore")
        soup = BeautifulSoup(html, "lxml")
        titulo = extrair_titulo_pagina(soup)
        campus = inferir_campus(meta.slug, titulo, meta.contexto)
        prioridade = inferir_prioridade_fonte(meta.contexto, "faq_qa")
        for idx, (pergunta, resposta, links) in enumerate(extrair_acordeoes_elementor(soup), start=1):
            texto = f"Pergunta: {pergunta}\nResposta: {resposta}"
            hash_texto = _hash_texto(texto)
            if hash_texto in hashes_vistos:
                continue
            hashes_vistos.add(hash_texto)
            chunks.append(
                ChunkPrata(
                    chunk_id=f"{meta.contexto}__{meta.slug}__qa_{idx:03d}",
                    contexto=meta.contexto,
                    slug=meta.slug,
                    tipo_conteudo="faq_qa",
                    titulo=titulo,
                    secao=pergunta,
                    campus=campus,
                    prioridade_fonte=prioridade,
                    texto=texto,
                    url_fonte=meta.url,
                    links_referenciados=links,
                    hash_conteudo=hash_texto,
                    versao_parser=VERSAO_PARSER_HTML,
                )
            )

    destino = diretorio_prata / "faqs" / "chunks_faqs.jsonl"
    _gravar_jsonl_atomico(destino, chunks)
    logger.info(
        "[prata:faqs] %d páginas -> %d chunks Q&A (%.2fs) -> %s",
        len(registros),
        len(chunks),
        time.perf_counter() - inicio,
        destino,
    )
    return chunks


def processar_paginas_para_prata(diretorio_bronze: Path, diretorio_prata: Path) -> list[ChunkPrata]:
    """Limpa e segmenta páginas HTML gerais (cursos, cops, servicos, institucional, documentos)."""
    inicio = time.perf_counter()
    contextos = ("cursos", "cops", "servicos", "institucional", "documentos")
    registros: list[MetadadosBronze] = []
    for ctx in contextos:
        registros.extend(_carregar_registros_html_bronze(diretorio_bronze / ctx))

    chunks: list[ChunkPrata] = []
    hashes_vistos: set[str] = set()
    for meta in registros:
        caminho = Path(meta.caminho_html)
        if not caminho.exists():
            continue
        html = caminho.read_text(encoding="utf-8", errors="ignore")
        soup = BeautifulSoup(html, "lxml")
        titulo = extrair_titulo_pagina(soup)
        campus = inferir_campus(meta.slug, titulo, meta.contexto)
        prioridade = inferir_prioridade_fonte(meta.contexto, "pagina_html")
        texto_principal, links = extrair_texto_principal(soup)
        ano_vigencia = extrair_ano_vigencia(meta.slug, titulo, texto_principal)
        for idx, (secao, trecho) in enumerate(segmentar_por_secoes(texto_principal, secao_padrao=titulo), start=1):
            hash_texto = _hash_texto(trecho)
            if hash_texto in hashes_vistos:
                continue
            hashes_vistos.add(hash_texto)
            chunks.append(
                ChunkPrata(
                    chunk_id=f"{meta.contexto}__{meta.slug}__p_{idx:03d}",
                    contexto=meta.contexto,
                    slug=meta.slug,
                    tipo_conteudo="pagina_html",
                    titulo=titulo,
                    secao=secao,
                    campus=campus,
                    prioridade_fonte=prioridade,
                    texto=trecho,
                    url_fonte=meta.url,
                    links_referenciados=links,
                    hash_conteudo=hash_texto,
                    versao_parser=VERSAO_PARSER_HTML,
                    ano_vigencia=ano_vigencia,
                )
            )

    destino = diretorio_prata / "paginas" / "chunks_paginas.jsonl"
    _gravar_jsonl_atomico(destino, chunks)
    logger.info(
        "[prata:paginas] %d páginas -> %d chunks (%.2fs) -> %s",
        len(registros),
        len(chunks),
        time.perf_counter() - inicio,
        destino,
    )
    return chunks
