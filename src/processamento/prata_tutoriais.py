import hashlib
from io import BytesIO
import logging
from pathlib import Path
import time

from bs4 import BeautifulSoup
import httpx
import numpy as np
from PIL import Image
from rapidocr_onnxruntime import RapidOCR

from core.config import VERSAO_PARSER_DOCS
from ingestao.comum.escritor_bronze import carregar_proveniencia, escrever_atomico_texto
from core.modelos import ChunkPrata, MetadadosBronze
from processamento.limpeza_html import extrair_titulo_pagina, segmentar_texto

logger = logging.getLogger(__name__)

_SLUGS_TUTORIAIS = {
    "matricula-veteranos",
    "acesso-email-institucional",
    "cadastro-no-sigaa",
    "cadastro-no-sigaa-celular",
}


def extrair_urls_slides_tutorial(html: str) -> list[str]:
    """Extrai URLs de imagens de slides dentro do conteúdo principal do tutorial."""
    soup = BeautifulSoup(html, "lxml")
    raiz = soup.select_one(".entry-content") or soup.find("main")
    if raiz is None:
        return []

    urls: list[str] = []
    for img in raiz.find_all("img"):
        src = str(img.get("data-src") or img.get("src") or "").strip()
        if not src.startswith("http"):
            continue
        lower = src.lower()
        if "/wp-content/uploads/" not in lower:
            continue
        if not lower.endswith((".png", ".jpg", ".jpeg", ".webp")):
            continue
        if src not in urls:
            urls.append(src)
    return urls


def _ocr_imagem_bytes(motor: RapidOCR, conteudo: bytes) -> str:
    imagem = Image.open(BytesIO(conteudo)).convert("RGB")
    imagem.thumbnail((1400, 1400))
    resultado, _ = motor(np.array(imagem))
    if not resultado:
        return ""
    linhas = [item[1].strip() for item in resultado if len(item) >= 2 and item[1].strip()]
    return "\n".join(linhas)


def processar_tutoriais_para_prata(
    diretorio_bronze: Path,
    diretorio_prata: Path,
    cliente: httpx.Client | None = None,
) -> list[ChunkPrata]:
    """Extrai texto via OCR dos slides PNG dos tutoriais e salva chunks_tutoriais.jsonl."""
    inicio = time.perf_counter()
    prov_file = diretorio_bronze / "tutoriais" / "tutoriais__proveniencia.json"
    if not prov_file.exists():
        return []

    itens = carregar_proveniencia(prov_file)
    ultimos = {item.slug: item for item in itens if item.slug in _SLUGS_TUTORIAIS}
    if not ultimos:
        return []

    motor = RapidOCR()
    chunks: list[ChunkPrata] = []
    cliente_proprio = cliente is None
    http = cliente or httpx.Client(timeout=15.0)

    try:
        for slug, meta in ultimos.items():
            caminho = Path(meta.caminho_html)
            if not caminho.exists():
                continue
            html = caminho.read_text(encoding="utf-8", errors="ignore")
            titulo = extrair_titulo_pagina(BeautifulSoup(html, "lxml"))
            urls_slides = extrair_urls_slides_tutorial(html)
            if not urls_slides:
                continue

            logger.info("[prata:tutoriais] Processando %s (%d slides)...", slug, len(urls_slides))

            textos_slides: list[str] = []
            for idx_slide, url_img in enumerate(urls_slides, start=1):
                try:
                    resp = http.get(url_img, follow_redirects=True)
                    resp.raise_for_status()
                    texto_slide = _ocr_imagem_bytes(motor, resp.content)
                    if texto_slide:
                        textos_slides.append(f"[Slide {idx_slide}]\n{texto_slide}")
                except Exception as exc:
                    logger.warning("[prata:tutoriais] Falha OCR %s slide %d: %s", slug, idx_slide, exc)

            texto_completo = "\n\n".join(textos_slides).strip()
            if not texto_completo:
                continue

            for idx_chunk, trecho in enumerate(segmentar_texto(texto_completo), start=1):
                chunks.append(
                    ChunkPrata(
                        chunk_id=f"tutoriais__{slug}__ocr_{idx_chunk:03d}",
                        contexto="tutoriais",
                        slug=slug,
                        tipo_conteudo="tutorial_ocr",
                        titulo=titulo,
                        secao=f"Passo a passo (Parte {idx_chunk})",
                        campus="geral",
                        prioridade_fonte=1.20,
                        texto=trecho,
                        url_fonte=meta.url,
                        links_referenciados=[],
                        hash_conteudo=hashlib.sha256(trecho.encode("utf-8")).hexdigest(),
                        versao_parser=VERSAO_PARSER_DOCS,
                    )
                )
    finally:
        if cliente_proprio:
            http.close()

    destino = diretorio_prata / "tutoriais" / "chunks_tutoriais.jsonl"
    destino.parent.mkdir(parents=True, exist_ok=True)
    conteudo = "\n".join(c.model_dump_json() for c in chunks)
    if conteudo:
        conteudo += "\n"
    escrever_atomico_texto(destino, conteudo)

    logger.info(
        "[prata:tutoriais] %d tutoriais -> %d chunks OCR (%.2fs) -> %s",
        len(ultimos),
        len(chunks),
        time.perf_counter() - inicio,
        destino,
    )
    return chunks
