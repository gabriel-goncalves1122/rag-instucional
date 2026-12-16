from __future__ import annotations

from collections import OrderedDict
from collections.abc import Iterator
from functools import lru_cache
import json
import logging
from fastmcp import FastMCP
import httpx
from pydantic import BaseModel
from starlette.requests import Request
from starlette.responses import JSONResponse, StreamingResponse

from core.config import (
    CAMINHO_BANCO_OURO,
    DIMENSAO_EMBEDDING,
    MCP_HOST,
    MCP_PORT,
    MODELO_EMBEDDING,
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
)
from core.logging_config import configurar_logging
from core.modelos import CursoEstruturado
from ia.cliente_ollama import gerar_resposta_ollama, gerar_resposta_ollama_stream
from ia.prompt_rag import montar_mensagens_rag
from indexacao.consulta_expansao import (
    contextualizar_consulta,
    detectar_campus_na_consulta,
    expandir_consulta,
    selecionar_trechos_diversos,
)
from indexacao.embedder import gerar_embedding_consulta
from indexacao.repositorio_duckdb import RepositorioOuroDuckDB, ResultadoBuscaOuro

logger = logging.getLogger(__name__)

mcp = FastMCP("prg-unifei-rag")

_CONTATOS_SETORES: dict[str, dict[str, str]] = {
    "cops": {
        "setor": "COPS — Coordenação de Processos Seletivos",
        "email": "cops@unifei.edu.br",
        "telefone": "(35) 3629-1630 / 3629-1409",
        "url": "https://prg.unifei.edu.br/cops/",
    },
    "cra_itajuba": {
        "setor": "CRA — Coordenação de Registro Acadêmico (Itajubá)",
        "email": "cragraduacao@unifei.edu.br",
        "telefone": "WhatsApp (35) 3629-1416",
        "url": "https://prg.unifei.edu.br/cra/",
    },
    "cpaa_itajuba": {
        "setor": "CPAA — Coordenação Pedagógica e de Acompanhamento Acadêmico (Itajubá)",
        "email": "cibele.cunha@unifei.edu.br / debora@unifei.edu.br",
        "telefone": "(35) 3629-1995",
        "url": "https://prg.unifei.edu.br/cpaa/",
    },
    "cceae_itajuba": {
        "setor": "CCEAE — Estágios e Egressos (Itajubá)",
        "email": "estagio.itajuba@unifei.edu.br",
        "telefone": "(35) 3629-1473 / 3629-1128",
        "url": "https://prg.unifei.edu.br/cceae/",
    },
    "deg_itabira": {
        "setor": "DEG / CAAI / CRAI — Graduação Campus Itabira",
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
    return JSONResponse({"status": "ok"})


@mcp.tool()
def buscar_base_prg(
    pergunta: str,
    contexto: str | None = None,
    top_k: int = 5,
) -> list[TrechoEncontrado]:
    """Busca híbrida (Vetorial + BM25) na Camada Ouro da PRG/UNIFEI."""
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


def _salvar_no_cache(chave: tuple[str, str | None], valor: RespostaRAG) -> None:
    if chave in _CACHE_RESPOSTAS:
        _CACHE_RESPOSTAS.move_to_end(chave)
    _CACHE_RESPOSTAS[chave] = valor
    if len(_CACHE_RESPOSTAS) > _MAX_CACHE:
        _CACHE_RESPOSTAS.popitem(last=False)


@lru_cache(maxsize=1)
def _obter_cliente_ollama() -> httpx.Client:
    return httpx.Client(timeout=120.0)


def _curso_para_trecho(curso: CursoEstruturado) -> ResultadoBuscaOuro:
    texto = (
        f"Curso: {curso.nome} | Campus: {curso.campus}\n"
        f"Unidade Acadêmica: {curso.unidade_academica}\n"
        f"Coordenador(a): {curso.coordenador}\n"
        f"Duração: {curso.duracao} | Turno: {curso.turno}\n"
        f"E-mail: {curso.email}\n"
        f"Links: [Página do Curso]({curso.url_curso}) | "
        f"[Projeto Pedagógico (PPC) no SIGAA]({curso.url_ppc_sigaa}) | "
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


def _buscar_trechos_diversos(
    pergunta: str,
    contexto: str | None = None,
    historico: list[dict[str, str]] | None = None,
):
    pergunta_ctx = contextualizar_consulta(pergunta, historico)
    campus_auto = detectar_campus_na_consulta(pergunta_ctx)
    consulta = expandir_consulta(pergunta_ctx)
    emb = gerar_embedding_consulta(consulta, MODELO_EMBEDDING)
    with RepositorioOuroDuckDB(CAMINHO_BANCO_OURO, dimensao=DIMENSAO_EMBEDDING, read_only=True) as repo:
        cursos_match = repo.buscar_cursos_por_texto(pergunta_ctx, campus=campus_auto)
        candidatos = repo.buscar_hibrido(consulta, emb, top_k=5, contexto=contexto, campus=campus_auto)
    trechos_cursos = [_curso_para_trecho(c) for c in cursos_match]
    trechos_rag = selecionar_trechos_diversos(candidatos, limite=3)
    return [*trechos_cursos, *trechos_rag][:4]


@mcp.custom_route("/chat/stream", methods=["POST"])
async def chat_stream(request: Request) -> StreamingResponse | JSONResponse:
    """Rota HTTP de streaming NDJSON para a interface Streamlit."""
    body = await request.json()
    pergunta = str(body.get("pergunta", "")).strip()
    if not pergunta:
        return JSONResponse({"erro": "A pergunta não pode ser vazia."}, status_code=400)
    contexto = body.get("contexto")
    historico = body.get("historico") or None

    chave_cache = (pergunta.lower(), contexto)
    if not historico and chave_cache in _CACHE_RESPOSTAS:
        cached = _CACHE_RESPOSTAS[chave_cache]

        def _iter_cache() -> Iterator[str]:
            yield json.dumps({"token": cached.resposta}, ensure_ascii=False) + "\n"
            yield json.dumps({"done": True, "fontes": cached.fontes}, ensure_ascii=False) + "\n"

        return StreamingResponse(_iter_cache(), media_type="application/x-ndjson")

    trechos = _buscar_trechos_diversos(pergunta, contexto=contexto, historico=historico)
    mensagens = montar_mensagens_rag(pergunta, trechos, historico=historico)
    fontes = list(dict.fromkeys(t.url_fonte for t in trechos))

    def _iter_stream() -> Iterator[str]:
        partes: list[str] = []
        for token in gerar_resposta_ollama_stream(
            mensagens=mensagens,
            base_url=OLLAMA_BASE_URL,
            modelo=OLLAMA_MODEL,
            cliente=_obter_cliente_ollama(),
        ):
            partes.append(token)
            yield json.dumps({"token": token}, ensure_ascii=False) + "\n"
        if not historico and partes:
            _salvar_no_cache(chave_cache, RespostaRAG(resposta="".join(partes).strip(), fontes=fontes))
        yield json.dumps({"done": True, "fontes": fontes}, ensure_ascii=False) + "\n"

    return StreamingResponse(_iter_stream(), media_type="application/x-ndjson")


@mcp.tool()
def responder_duvida_prg(
    pergunta: str,
    contexto: str | None = None,
    historico: list[dict[str, str]] | None = None,
) -> RespostaRAG:
    """Executa o fluxo RAG completo: busca na Camada Ouro e sintetiza resposta com o Ollama."""
    chave_cache = (pergunta.strip().lower(), contexto)
    if not historico and chave_cache in _CACHE_RESPOSTAS:
        return _CACHE_RESPOSTAS[chave_cache]

    trechos = _buscar_trechos_diversos(pergunta, contexto=contexto, historico=historico)
    mensagens = montar_mensagens_rag(pergunta, trechos, historico=historico)
    texto_resposta = gerar_resposta_ollama(
        mensagens=mensagens,
        base_url=OLLAMA_BASE_URL,
        modelo=OLLAMA_MODEL,
        cliente=_obter_cliente_ollama(),
    )

    fontes = list(dict.fromkeys(t.url_fonte for t in trechos))
    resultado = RespostaRAG(resposta=texto_resposta, fontes=fontes)
    if not historico:
        _salvar_no_cache(chave_cache, resultado)
    return resultado


@mcp.tool()
def consultar_curso(nome: str, campus: str | None = None) -> list[CursoEstruturado]:
    """Consulta dados estruturados de cursos de graduação (duração, turno, e-mail, PPC no SIGAA)."""
    with RepositorioOuroDuckDB(CAMINHO_BANCO_OURO, dimensao=DIMENSAO_EMBEDDING, read_only=True) as repo:
        return repo.buscar_cursos(nome, campus=campus)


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
    """Inicia o servidor FastMCP via HTTP após pré-aquecer o modelo de embeddings."""
    configurar_logging()
    gerar_embedding_consulta("warmup", MODELO_EMBEDDING)
    logger.info("Iniciando FastMCP em http://%s:%d (modelo=%s)", MCP_HOST, MCP_PORT, OLLAMA_MODEL)
    mcp.run(transport="http", host=MCP_HOST, port=MCP_PORT)


if __name__ == "__main__":
    executar()
