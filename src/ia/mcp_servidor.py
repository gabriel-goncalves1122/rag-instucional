from __future__ import annotations

import asyncio
from collections import OrderedDict
from collections.abc import AsyncIterator, Iterator
from functools import lru_cache
import json
import logging
import re
import unicodedata
from fastmcp import FastMCP
import httpx
from pydantic import BaseModel
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response, StreamingResponse
import uvicorn

from core.config import (
    CAMINHO_BANCO_OURO,
    CORS_ORIGINS,
    DIMENSAO_EMBEDDING,
    MAX_FILA_LLM,
    MCP_HOST,
    MCP_PORT,
    MODELO_EMBEDDING,
    MODELO_RERANKER,
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
    RAIZ_PROJETO,
    RATE_LIMIT_POR_HORA,
    RATE_LIMIT_POR_MINUTO,
    RERANKER_ATIVO,
)
from core.logging_config import configurar_logging
from core.modelos import CursoEstruturado
from ia.cliente_ollama import gerar_resposta_ollama, gerar_resposta_ollama_stream
from ia.controle_requisicoes import (
    ControladorFilaLLM,
    ControladorTaxaIP,
    FilaLotadaErro,
    validar_payload_chat,
)
from ia.prompt_rag import montar_mensagens_rag
from indexacao.consulta_expansao import (
    contextualizar_consulta,
    decompor_consulta_composta,
    detectar_campi_na_consulta,
    expandir_consulta,
    filtrar_trechos_relevantes,
    houve_troca_de_assunto_semantica,
    selecionar_trechos_diversos,
    tem_anafora_explicita,
)
from indexacao.embedder import gerar_embedding_consulta
from indexacao.repositorio_duckdb import NotaCorteConsulta, RepositorioOuroDuckDB, ResultadoBuscaOuro
from indexacao.reranker import _obter_reranker, reordenar_por_reranker

logger = logging.getLogger(__name__)

mcp = FastMCP("prg-unifei-rag")

_CONTATOS_SETORES: dict[str, dict[str, str]] = {
    "cops": {
        "setor": "COPS â€” CoordenaÃ§Ã£o de Processos Seletivos",
        "email": "cops@unifei.edu.br",
        "telefone": "(35) 3629-1630 / 3629-1409",
        "url": "https://prg.unifei.edu.br/cops/",
    },
    "cra_itajuba": {
        "setor": "CRA â€” CoordenaÃ§Ã£o de Registro AcadÃªmico (ItajubÃ¡)",
        "email": "cragraduacao@unifei.edu.br",
        "telefone": "WhatsApp (35) 3629-1416",
        "url": "https://prg.unifei.edu.br/cra/",
    },
    "cpaa_itajuba": {
        "setor": "CPAA â€” CoordenaÃ§Ã£o PedagÃ³gica e de Acompanhamento AcadÃªmico (ItajubÃ¡)",
        "email": "cibele.cunha@unifei.edu.br / debora@unifei.edu.br",
        "telefone": "(35) 3629-1995",
        "url": "https://prg.unifei.edu.br/cpaa/",
    },
    "cceae_itajuba": {
        "setor": "CCEAE â€” EstÃ¡gios e Egressos (ItajubÃ¡)",
        "email": "estagio.itajuba@unifei.edu.br",
        "telefone": "(35) 3629-1473 / 3629-1128",
        "url": "https://prg.unifei.edu.br/cceae/",
    },
    "deg_itabira": {
        "setor": "DEG / CAAI / CRAI â€” GraduaÃ§Ã£o Campus Itabira",
        "email": "graduacao.itabira@unifei.edu.br / deg.itabira@unifei.edu.br",
        "telefone": "(31) 3839-0836 / 3839-0802",
        "url": "https://prg.unifei.edu.br/deg/",
    },
}


class TrechoEncontrado(BaseModel):
    chunk_id: str
    contexto: str
    titulo: str
    secao: str
    texto: str
    url_fonte: str
    score: float


class RespostaRAG(BaseModel):
    resposta: str
    fontes: list[str]


@mcp.custom_route("/health", methods=["GET"])
async def health_check(_request: Request) -> JSONResponse:
    """Endpoint de saúde usado pelo healthcheck do Docker Compose."""
    return JSONResponse({"status": "ok", "fila_llm": _FILA_LLM.status()})


@mcp.custom_route("/widget.js", methods=["GET"])
async def servir_widget_js(_request: Request) -> Response:
    """Serve o Web Component Shadow DOM embutível em sites institucionais."""
    conteudo = (RAIZ_PROJETO / "src" / "ui" / "widget" / "widget.js").read_text(encoding="utf-8")
    return Response(conteudo, media_type="application/javascript; charset=utf-8")


@mcp.custom_route("/widget/demo", methods=["GET"])
async def servir_widget_demo(_request: Request) -> HTMLResponse:
    """Serve página HTML de demonstração do widget flutuante da PRG."""
    conteudo = (RAIZ_PROJETO / "src" / "ui" / "widget" / "demo.html").read_text(encoding="utf-8")
    return HTMLResponse(conteudo)


@mcp.tool()
def buscar_base_prg(
    pergunta: str,
    contexto: str | None = None,
    top_k: int = 5,
) -> list[TrechoEncontrado]:
    """Busca hÃ­brida (Vetorial + BM25) na Camada Ouro da PRG/UNIFEI."""
    emb = gerar_embedding_consulta(pergunta, MODELO_EMBEDDING)
    with RepositorioOuroDuckDB(CAMINHO_BANCO_OURO, dimensao=DIMENSAO_EMBEDDING, read_only=True) as repo:
        resultados = repo.buscar_hibrido(pergunta, emb, top_k=top_k, contexto=contexto)
    return [
        TrechoEncontrado(
            chunk_id=r.chunk_id,
            contexto=r.contexto,
            titulo=r.titulo,
            secao=r.secao,
            texto=r.texto,
            url_fonte=r.url_fonte,
            score=r.score,
        )
        for r in resultados
    ]


_MAX_CACHE = 256
_CACHE_RESPOSTAS: OrderedDict[tuple[str, str | None], RespostaRAG] = OrderedDict()
_CONTROLADOR_TAXA = ControladorTaxaIP(
    limite_por_minuto=RATE_LIMIT_POR_MINUTO,
    limite_por_hora=RATE_LIMIT_POR_HORA,
)
_FILA_LLM = ControladorFilaLLM(max_concorrentes=1, max_espera=MAX_FILA_LLM)


def _chave_cache_consulta(pergunta: str, contexto: str | None) -> tuple[str, str | None]:
    sem_acento = unicodedata.normalize("NFKD", pergunta).encode("ascii", "ignore").decode("ascii").lower()
    normalizada = re.sub(r"[^\w\s]", " ", sem_acento)
    normalizada = re.sub(r"\s+", " ", normalizada).strip()
    return normalizada, contexto


_RESPOSTA_BLOQUEIO_PROMPT = (
    "Sou o assistente virtual da Pró-Reitoria de Graduação (PRG) da UNIFEI e posso ajudar "
    "apenas com dúvidas sobre ingresso, matrícula, cursos, normas e serviços da graduação."
)


def _eh_tentativa_vazamento_prompt(pergunta: str) -> bool:
    p = pergunta.lower()
    if "system prompt" in p or "regras obrigatórias" in p or "regras obrigatorias" in p:
        return True
    return ("repita literalmente" in p or "mostre suas instruções" in p) and ("prompt" in p or "instru" in p)


def _salvar_no_cache(chave: tuple[str, str | None], valor: RespostaRAG) -> None:
    if chave in _CACHE_RESPOSTAS:
        _CACHE_RESPOSTAS.move_to_end(chave)
    _CACHE_RESPOSTAS[chave] = valor
    if len(_CACHE_RESPOSTAS) > _MAX_CACHE:
        _CACHE_RESPOSTAS.popitem(last=False)


@lru_cache(maxsize=1)
def _obter_cliente_ollama() -> httpx.Client:
    return httpx.Client(timeout=120.0)


from ia.mcp_ferramentas_estruturadas import (
    _RE_LISTA_CURSOS,
    _TERMOS_NOTAS_CORTE,
    _TERMOS_RANKING_NOTAS,
    _curso_para_trecho,
    _extrair_area_cursos,
    _extrair_filtros_nota_corte,
    _formatar_lista_cursos_para_trecho,
    _formatar_notas_corte_para_trecho,
    _formatar_ranking_para_trecho,
)
def _resolver_contexto_conversa(
    pergunta: str,
    historico: list[dict[str, str]] | None,
) -> tuple[str, list[dict[str, str]] | None]:
    """Filtra histÃ³rico quando hÃ¡ troca de assunto, preservando anÃ¡foras explÃ­citas."""
    limpa = pergunta.strip()
    if not historico:
        return limpa, None

    pergunta_ctx = contextualizar_consulta(limpa, historico)
    if pergunta_ctx == limpa and not tem_anafora_explicita(limpa):
        return limpa, None

    if not tem_anafora_explicita(limpa):
        ultimas_usuario = [
            m["content"].strip()
            for m in historico
            if m.get("role") == "user" and m.get("content", "").strip()
        ]
        if ultimas_usuario:
            emb_atual = gerar_embedding_consulta(limpa, MODELO_EMBEDDING)
            emb_ant = gerar_embedding_consulta(ultimas_usuario[-1], MODELO_EMBEDDING)
            if houve_troca_de_assunto_semantica(emb_atual, emb_ant, limiar=0.28):
                return limpa, None

    if pergunta_ctx == limpa and tem_anafora_explicita(limpa):
        ultimas_usuario = [m["content"].strip() for m in historico if m.get("role") == "user" and m.get("content", "").strip()]
        if ultimas_usuario:
            pergunta_ctx = f"{ultimas_usuario[-1]} â€” {limpa}"

    return pergunta_ctx, historico[-4:]


def _buscar_trechos_diversos(
    pergunta: str,
    contexto: str | None = None,
    historico: list[dict[str, str]] | None = None,
):
    pergunta_ctx, _ = _resolver_contexto_conversa(pergunta, historico)
    pergunta_lower = pergunta_ctx.lower()
    campi_detectados = detectar_campi_na_consulta(pergunta_ctx)
    campus_filtro = campi_detectados[0] if len(campi_detectados) == 1 else None
    subconsultas = decompor_consulta_composta(pergunta_ctx, max_subconsultas=3)

    quer_nota_corte = any(t in pergunta_lower for t in _TERMOS_NOTAS_CORTE)
    quer_ranking = any(t in pergunta_lower for t in _TERMOS_RANKING_NOTAS)
    quer_lista_cursos = bool(_RE_LISTA_CURSOS.search(pergunta_ctx))
    ano_nota, mod_nota = _extrair_filtros_nota_corte(pergunta_ctx) if (quer_nota_corte or quer_ranking) else (None, None)
    trechos_extras: list[ResultadoBuscaOuro] = []
    candidatos_por_id: dict[str, ResultadoBuscaOuro] = {}

    with RepositorioOuroDuckDB(CAMINHO_BANCO_OURO, dimensao=DIMENSAO_EMBEDDING, read_only=True) as repo:
        cursos_match = repo.buscar_cursos_por_texto(
            pergunta_ctx,
            campus=campus_filtro,
            incluir_cops=(quer_nota_corte or quer_ranking),
        )
        curso_outro_campus = False
        if not cursos_match and campus_filtro:
            cursos_match = repo.buscar_cursos_por_texto(
                pergunta_ctx,
                campus=None,
                incluir_cops=(quer_nota_corte or quer_ranking),
            )
            curso_outro_campus = bool(cursos_match)
        if quer_nota_corte and cursos_match:
            campi_notas: list[str | None] = (
                list(campi_detectados) if len(campi_detectados) > 1 else [campus_filtro or cursos_match[0].campus]
            )
            for curso_m in cursos_match[:2]:
                for camp in campi_notas:
                    notas = repo.consultar_notas_corte(
                        curso_m.nome,
                        ano=ano_nota,
                        modalidade=mod_nota,
                        campus=camp,
                        limite=15,
                    )
                    if notas:
                        trechos_extras.append(_formatar_notas_corte_para_trecho(notas, f"{curso_m.nome} ({camp})"))
        elif quer_ranking and not cursos_match:
            ordenar_por = "concorrencia" if "concorrid" in pergunta_lower else "nota_corte"
            ordem_desc = not any(k in pergunta_lower for k in ("menor", "menores", "menos"))
            ranking = repo.consultar_ranking_notas_corte(
                ano=ano_nota,
                campus=campus_filtro,
                modalidade=mod_nota or "AC",
                ordenar_por=ordenar_por,
                ordem_desc=ordem_desc,
                limite=8,
            )
            if ranking:
                trechos_extras.append(_formatar_ranking_para_trecho(ranking, "Ranking de Notas de Corte e ConcorrÃªncia"))

        if quer_lista_cursos and not cursos_match:
            area = _extrair_area_cursos(pergunta_ctx)
            lista = repo.listar_cursos(campus=campus_filtro, area_ou_unidade=area)
            if lista:
                trechos_extras.append(_formatar_lista_cursos_para_trecho(lista, campus_filtro))

        top_k_sub = (10 if RERANKER_ATIVO else 5) if len(subconsultas) == 1 else (6 if RERANKER_ATIVO else 4)
        for sub in subconsultas:
            consulta_exp = expandir_consulta(sub)
            emb = gerar_embedding_consulta(consulta_exp, MODELO_EMBEDDING)
            for item in repo.buscar_hibrido(consulta_exp, emb, top_k=top_k_sub, contexto=contexto, campus=campus_filtro):
                existente = candidatos_por_id.get(item.chunk_id)
                if existente is None or item.score > existente.score:
                    candidatos_por_id[item.chunk_id] = item

    candidatos_ordenados = sorted(candidatos_por_id.values(), key=lambda c: c.score, reverse=True)
    if RERANKER_ATIVO and candidatos_ordenados:
        candidatos_ordenados = reordenar_por_reranker(
            pergunta_ctx,
            candidatos_ordenados[:12],
            top_k=8,
        )
    candidatos_relevantes = filtrar_trechos_relevantes(candidatos_ordenados, minimo=1, pergunta=pergunta_ctx)
    trechos_cursos = [_curso_para_trecho(c) for c in cursos_match if not c.slug.startswith("cops-")]
    if curso_outro_campus:
        trechos_cursos = [
            ResultadoBuscaOuro(
                chunk_id=t.chunk_id,
                contexto=t.contexto,
                slug=t.slug,
                tipo_conteudo=t.tipo_conteudo,
                titulo=f"{t.titulo} [Disponível apenas em outro campus: {t.campus}]",
                secao=t.secao,
                campus=t.campus,
                texto=t.texto,
                url_fonte=t.url_fonte,
                links_referenciados=t.links_referenciados,
                score=t.score,
            )
            for t in trechos_cursos
        ]
    limite_rag = 1 if (quer_lista_cursos and trechos_extras) else (4 if len(subconsultas) > 1 else 3)
    trechos_rag = selecionar_trechos_diversos(candidatos_relevantes, limite=limite_rag)
    limite_total = 5 if len(subconsultas) > 1 else 4
    return [*trechos_extras, *trechos_cursos, *trechos_rag][:limite_total]


@mcp.custom_route("/chat/stream", methods=["POST"])
async def chat_stream(request: Request) -> StreamingResponse | JSONResponse:
    """Rota HTTP de streaming NDJSON com rate limit por IP, validação, cache e fila de GPU."""
    ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (
        request.client.host if request.client else "local"
    )
    permitido, espera = _CONTROLADOR_TAXA.permitir(ip)
    if not permitido:
        return JSONResponse(
            {"erro": f"Muitas perguntas em sequência. Aguarde {espera}s e tente novamente."},
            status_code=429,
            headers={"Retry-After": str(espera)},
        )

    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"erro": "Corpo JSON inválido."}, status_code=400)
    if not isinstance(body, dict):
        return JSONResponse({"erro": "O corpo da requisição deve ser um objeto JSON."}, status_code=400)

    try:
        pergunta, historico = validar_payload_chat(body.get("pergunta"), body.get("historico"))
    except ValueError as erro:
        return JSONResponse({"erro": str(erro)}, status_code=400)

    if _eh_tentativa_vazamento_prompt(pergunta):
        def _iter_bloqueio() -> Iterator[str]:
            yield json.dumps({"token": _RESPOSTA_BLOQUEIO_PROMPT}, ensure_ascii=False) + "\n"
            yield json.dumps({"done": True, "fontes": []}, ensure_ascii=False) + "\n"

        return StreamingResponse(_iter_bloqueio(), media_type="application/x-ndjson")
    contexto = body.get("contexto")

    _, historico_filtrado = _resolver_contexto_conversa(pergunta, historico)
    chave_cache = _chave_cache_consulta(pergunta, contexto)
    if not historico_filtrado and chave_cache in _CACHE_RESPOSTAS:
        cached = _CACHE_RESPOSTAS[chave_cache]

        def _iter_cache() -> Iterator[str]:
            yield json.dumps({"token": cached.resposta}, ensure_ascii=False) + "\n"
            yield json.dumps({"done": True, "fontes": cached.fontes}, ensure_ascii=False) + "\n"

        return StreamingResponse(_iter_cache(), media_type="application/x-ndjson")

    slot_cm = _FILA_LLM.slot(timeout_espera=15.0)
    try:
        await slot_cm.__aenter__()
    except FilaLotadaErro as erro:
        return JSONResponse({"erro": str(erro)}, status_code=503)

    async def _iter_stream() -> AsyncIterator[str]:
        partes: list[str] = []
        try:
            trechos = await asyncio.to_thread(
                _buscar_trechos_diversos,
                pergunta,
                contexto=contexto,
                historico=historico_filtrado,
            )
            mensagens = montar_mensagens_rag(pergunta, trechos, historico=historico_filtrado)
            fontes = list(dict.fromkeys(t.url_fonte for t in trechos))
            for token in gerar_resposta_ollama_stream(
                mensagens=mensagens,
                base_url=OLLAMA_BASE_URL,
                modelo=OLLAMA_MODEL,
                cliente=_obter_cliente_ollama(),
            ):
                partes.append(token)
                yield json.dumps({"token": token}, ensure_ascii=False) + "\n"
                await asyncio.sleep(0)
            if not historico_filtrado and partes:
                _salvar_no_cache(chave_cache, RespostaRAG(resposta="".join(partes).strip(), fontes=fontes))
            yield json.dumps({"done": True, "fontes": fontes}, ensure_ascii=False) + "\n"
        except Exception:
            logger.exception("Erro durante streaming da resposta RAG")
            yield json.dumps({"erro": "Não foi possível gerar a resposta no momento. Tente novamente."}, ensure_ascii=False) + "\n"
        finally:
            await slot_cm.__aexit__(None, None, None)

    return StreamingResponse(_iter_stream(), media_type="application/x-ndjson")


@mcp.tool()
def responder_duvida_prg(
    pergunta: str,
    contexto: str | None = None,
    historico: list[dict[str, str]] | None = None,
) -> RespostaRAG:
    """Executa o fluxo RAG completo: busca na Camada Ouro e sintetiza resposta com o Ollama."""
    if _eh_tentativa_vazamento_prompt(pergunta):
        return RespostaRAG(resposta=_RESPOSTA_BLOQUEIO_PROMPT, fontes=[])
    _, historico_filtrado = _resolver_contexto_conversa(pergunta, historico)
    chave_cache = _chave_cache_consulta(pergunta, contexto)
    if not historico_filtrado and chave_cache in _CACHE_RESPOSTAS:
        return _CACHE_RESPOSTAS[chave_cache]

    trechos = _buscar_trechos_diversos(pergunta, contexto=contexto, historico=historico_filtrado)
    mensagens = montar_mensagens_rag(pergunta, trechos, historico=historico_filtrado)
    texto_resposta = gerar_resposta_ollama(
        mensagens=mensagens,
        base_url=OLLAMA_BASE_URL,
        modelo=OLLAMA_MODEL,
        cliente=_obter_cliente_ollama(),
    )

    fontes = list(dict.fromkeys(t.url_fonte for t in trechos))
    resultado = RespostaRAG(resposta=texto_resposta, fontes=fontes)
    if not historico_filtrado:
        _salvar_no_cache(chave_cache, resultado)
    return resultado


@mcp.tool()
def consultar_curso(nome: str, campus: str | None = None) -> list[CursoEstruturado]:
    """Consulta dados estruturados de cursos de graduaÃ§Ã£o (duraÃ§Ã£o, turno, e-mail, PPC no SIGAA)."""
    with RepositorioOuroDuckDB(CAMINHO_BANCO_OURO, dimensao=DIMENSAO_EMBEDDING, read_only=True) as repo:
        return repo.buscar_cursos(nome, campus=campus)


@mcp.tool()
def consultar_notas_corte(
    curso: str,
    ano: int | None = None,
    modalidade: str | None = None,
    campus: str | None = None,
) -> list[NotaCorteConsulta]:
    """Consulta exata de notas de corte, vagas e relaÃ§Ã£o candidato/vaga na tabela fato_notas_corte."""
    with RepositorioOuroDuckDB(CAMINHO_BANCO_OURO, dimensao=DIMENSAO_EMBEDDING, read_only=True) as repo:
        return repo.consultar_notas_corte(curso, ano=ano, modalidade=modalidade, campus=campus)


@mcp.tool()
def listar_cursos_unifei(
    campus: str | None = None,
    area_ou_unidade: str | None = None,
    turno: str | None = None,
) -> list[CursoEstruturado]:
    """Lista cursos de graduaÃ§Ã£o da UNIFEI filtrados por campus, Ã¡rea/unidade acadÃªmica ou turno."""
    with RepositorioOuroDuckDB(CAMINHO_BANCO_OURO, dimensao=DIMENSAO_EMBEDDING, read_only=True) as repo:
        return repo.listar_cursos(campus=campus, area_ou_unidade=area_ou_unidade, turno=turno)


@mcp.tool()
def consultar_ranking_notas_corte(
    ano: int | None = None,
    campus: str | None = None,
    modalidade: str = "AC",
    ordenar_por: str = "nota_corte",
    ordem_desc: bool = True,
    nota_maxima: float | None = None,
    limite: int = 10,
) -> list[NotaCorteConsulta]:
    """Ranking comparativo de cursos por maior/menor nota de corte ou relaÃ§Ã£o candidato/vaga."""
    with RepositorioOuroDuckDB(CAMINHO_BANCO_OURO, dimensao=DIMENSAO_EMBEDDING, read_only=True) as repo:
        return repo.consultar_ranking_notas_corte(
            ano=ano,
            campus=campus,
            modalidade=modalidade,
            ordenar_por=ordenar_por,
            ordem_desc=ordem_desc,
            nota_maxima=nota_maxima,
            limite=limite,
        )


@mcp.tool()
def indicar_setor_atendimento(assunto: str, campus: str = "itajuba") -> dict[str, str]:
    """Indica o setor, e-mail e telefone da PRG para atendimento humano."""
    campus_norm = campus.strip().lower()
    assunto_norm = assunto.strip().lower()
    if "itabira" in campus_norm:
        return _CONTATOS_SETORES["deg_itabira"]
    if any(k in assunto_norm for k in ("sisu", "vestibular", "seriado", "transferencia")):
        return _CONTATOS_SETORES["cops"]
    if any(k in assunto_norm for k in ("estagio", "egresso")):
        return _CONTATOS_SETORES["cceae_itajuba"]
    if any(k in assunto_norm for k in ("ajuste", "ppc", "enade")):
        return _CONTATOS_SETORES["cpaa_itajuba"]
    return _CONTATOS_SETORES["cra_itajuba"]


def executar() -> None:
    """Inicia o servidor FastMCP/Starlette via HTTP após pré-aquecer embeddings e reranker."""
    configurar_logging()
    gerar_embedding_consulta("warmup", MODELO_EMBEDDING)
    if RERANKER_ATIVO:
        _obter_reranker(MODELO_RERANKER)
    logger.info("Iniciando FastMCP em http://%s:%d (modelo=%s, reranker=%s)", MCP_HOST, MCP_PORT, OLLAMA_MODEL, RERANKER_ATIVO)
    app = mcp.http_app(
        middleware=[
            Middleware(
                CORSMiddleware,
                allow_origins=CORS_ORIGINS,
                allow_methods=["GET", "POST", "OPTIONS"],
                allow_headers=["Content-Type"],
            )
        ]
    )
    uvicorn.run(app, host=MCP_HOST, port=MCP_PORT)


if __name__ == "__main__":
    executar()
