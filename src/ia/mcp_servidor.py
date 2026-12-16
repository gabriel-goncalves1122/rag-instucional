from __future__ import annotations

from collections import OrderedDict
from collections.abc import Iterator
from functools import lru_cache
import json
import logging
import re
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


_TERMOS_NOTAS_CORTE = (
    "nota de corte",
    "notas de corte",
    "concorrencia",
    "concorrência",
    "candidato por vaga",
    "candidato/vaga",
    "c x v",
)


def _formatar_notas_corte_para_trecho(
    notas: list[NotaCorteConsulta],
    nome_curso: str,
) -> ResultadoBuscaOuro:
    por_ano_campus: dict[tuple[int, str, str], list[NotaCorteConsulta]] = {}
    for n in notas:
        por_ano_campus.setdefault((n.ano, n.processo, n.campus), []).append(n)

    linhas: list[str] = []
    for (ano, processo, camp), itens in sorted(por_ano_campus.items(), reverse=True)[:4]:
        p = itens[0]
        cab = f"{processo.upper()} {ano} — {p.curso} ({camp})"
        if p.vagas is not None and p.candidatos is not None and p.relacao_cand_vaga is not None:
            cab += f" | {p.vagas} vagas, {p.candidatos} inscritos ({p.relacao_cand_vaga:.2f} cand/vaga)"
        mods = " | ".join(f"{i.modalidade}={i.nota_corte:.2f}" for i in itens)
        linhas.append(f"{cab}: {mods}")

    return ResultadoBuscaOuro(
        chunk_id="fato_notas_corte__sql",
        contexto="cops_arquivos",
        slug="candidato-vaga-nota-de-corte",
        tipo_conteudo="fato_notas_corte",
        titulo=f"Notas de Corte Oficiais — {nome_curso}",
        secao="Consulta Analítica (SISU)",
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
    elif "ampla concorrencia" in pergunta.lower() or "ampla concorrência" in pergunta.lower():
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
    r"\b(?:quais\s+(?:sao\s+|são\s+)?(?:os\s+)?cursos|lista\s+de\s+cursos|cursos\b.*\b(?:area|área|computacao|computação|engenharia|oferecem|existem|ofertados|oferecidos|tem))\b",
    re.I,
)
_AREAS_CURSOS = (
    "computacao", "computação", "engenharia", "licenciatura",
    "administracao", "administração", "fisica", "física",
    "matematica", "matemática", "quimica", "química", "software",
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
        secao="Ranking Analítico (SISU)",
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
        f"- {c.nome} ({c.campus}, {c.turno or 'Turno não informado'}, {c.duracao or 'Duração não informada'}) — [Página]({c.url_curso})"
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
        titulo=f"Cursos de Graduação da UNIFEI ({esc})",
        secao=f"Total listado: {len(cursos)} cursos",
        campus=campus or "geral",
        texto="\n".join(linhas),
        url_fonte="https://prg.unifei.edu.br/cursos/",
        score=1.06,
    )


def _resolver_contexto_conversa(
    pergunta: str,
    historico: list[dict[str, str]] | None,
) -> tuple[str, list[dict[str, str]] | None]:
    """Filtra histórico quando há troca de assunto, preservando anáforas explícitas."""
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
            pergunta_ctx = f"{ultimas_usuario[-1]} — {limpa}"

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
                trechos_extras.append(_formatar_ranking_para_trecho(ranking, "Ranking de Notas de Corte e Concorrência"))

        if quer_lista_cursos and not cursos_match:
            area = _extrair_area_cursos(pergunta_ctx)
            lista = repo.listar_cursos(campus=campus_filtro, area_ou_unidade=area)
            if lista:
                trechos_extras.append(_formatar_lista_cursos_para_trecho(lista, campus_filtro))

        top_k_sub = 5 if len(subconsultas) == 1 else 4
        for sub in subconsultas:
            consulta_exp = expandir_consulta(sub)
            emb = gerar_embedding_consulta(consulta_exp, MODELO_EMBEDDING)
            for item in repo.buscar_hibrido(consulta_exp, emb, top_k=top_k_sub, contexto=contexto, campus=campus_filtro):
                existente = candidatos_por_id.get(item.chunk_id)
                if existente is None or item.score > existente.score:
                    candidatos_por_id[item.chunk_id] = item

    candidatos_ordenados = sorted(candidatos_por_id.values(), key=lambda c: c.score, reverse=True)
    candidatos_relevantes = filtrar_trechos_relevantes(candidatos_ordenados, minimo=1, pergunta=pergunta_ctx)
    trechos_cursos = [_curso_para_trecho(c) for c in cursos_match if not c.slug.startswith("cops-")]
    limite_rag = 1 if (quer_lista_cursos and trechos_extras) else 5
    trechos_rag = selecionar_trechos_diversos(candidatos_relevantes, limite=limite_rag)
    return [*trechos_extras, *trechos_cursos, *trechos_rag][:5]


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

    _, historico_filtrado = _resolver_contexto_conversa(pergunta, historico)
    trechos = _buscar_trechos_diversos(pergunta, contexto=contexto, historico=historico_filtrado)
    mensagens = montar_mensagens_rag(pergunta, trechos, historico=historico_filtrado)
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

    _, historico_filtrado = _resolver_contexto_conversa(pergunta, historico)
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
    if not historico:
        _salvar_no_cache(chave_cache, resultado)
    return resultado


@mcp.tool()
def consultar_curso(nome: str, campus: str | None = None) -> list[CursoEstruturado]:
    """Consulta dados estruturados de cursos de graduação (duração, turno, e-mail, PPC no SIGAA)."""
    with RepositorioOuroDuckDB(CAMINHO_BANCO_OURO, dimensao=DIMENSAO_EMBEDDING, read_only=True) as repo:
        return repo.buscar_cursos(nome, campus=campus)


@mcp.tool()
def consultar_notas_corte(
    curso: str,
    ano: int | None = None,
    modalidade: str | None = None,
    campus: str | None = None,
) -> list[NotaCorteConsulta]:
    """Consulta exata de notas de corte, vagas e relação candidato/vaga na tabela fato_notas_corte."""
    with RepositorioOuroDuckDB(CAMINHO_BANCO_OURO, dimensao=DIMENSAO_EMBEDDING, read_only=True) as repo:
        return repo.consultar_notas_corte(curso, ano=ano, modalidade=modalidade, campus=campus)


@mcp.tool()
def listar_cursos_unifei(
    campus: str | None = None,
    area_ou_unidade: str | None = None,
    turno: str | None = None,
) -> list[CursoEstruturado]:
    """Lista cursos de graduação da UNIFEI filtrados por campus, área/unidade acadêmica ou turno."""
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
    """Ranking comparativo de cursos por maior/menor nota de corte ou relação candidato/vaga."""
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
    """Inicia o servidor FastMCP via HTTP após pré-aquecer o modelo de embeddings."""
    configurar_logging()
    gerar_embedding_consulta("warmup", MODELO_EMBEDDING)
    logger.info("Iniciando FastMCP em http://%s:%d (modelo=%s)", MCP_HOST, MCP_PORT, OLLAMA_MODEL)
    mcp.run(transport="http", host=MCP_HOST, port=MCP_PORT)


if __name__ == "__main__":
    executar()
