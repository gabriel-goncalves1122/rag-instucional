import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import logging
import math
import time

from core.config import (
    CAMINHO_BANCO_OURO,
    DIMENSAO_EMBEDDING,
    MODELO_EMBEDDING,
    RAIZ_PROJETO,
    RERANKER_ATIVO,
)
from core.logging_config import configurar_logging
from ia.mcp_servidor import (
    _buscar_trechos_diversos,
    _resolver_contexto_conversa,
    responder_duvida_prg,
)
from indexacao.consulta_expansao import detectar_campus_na_consulta, expandir_consulta
from indexacao.embedder import gerar_embedding_consulta
from indexacao.repositorio_duckdb import RepositorioOuroDuckDB
from indexacao.reranker import reordenar_por_reranker

logger = logging.getLogger(__name__)

_CASOS_CONSTELACAO_SQL: tuple[tuple[str, str, str], ...] = (
    (
        "Qual foi a nota de corte de Ciência da Computação no SISU 2026 em Itajubá?",
        "fato_notas_corte",
        "782.33",
    ),
    (
        "Quais cursos existem no campus de Pouso Alegre?",
        "lista_cursos",
        "Engenharia de Software",
    ),
    (
        "Quais são os cursos mais concorridos da UNIFEI em 2026?",
        "fato_notas_corte",
        "cand/vaga",
    ),
    (
        "Qual foi a nota de corte de Física Bacharelado em 2024 na cota LB_EP?",
        "fato_notas_corte",
        "LB_EP=",
    ),
)


def _avaliar_retrieval_hibrido(casos: list[dict[str, object]]) -> None:
    inicio = time.perf_counter()
    acertos_top1 = 0
    acertos_top3 = 0
    acertos_top5 = 0
    soma_rr = 0.0
    total_ctx = 0
    acertos_ctx = 0
    por_categoria: dict[str, dict[str, float]] = defaultdict(
        lambda: {"total": 0, "top1": 0, "top3": 0, "top5": 0, "rr": 0.0, "ctx_total": 0, "ctx_ok": 0}
    )
    falhas_url: list[tuple[str, str, list[str], list[str]]] = []
    falhas_ctx: list[tuple[str, str, list[str]]] = []

    with RepositorioOuroDuckDB(CAMINHO_BANCO_OURO, dimensao=DIMENSAO_EMBEDDING, read_only=True) as repo:
        for caso in casos:
            pergunta = str(caso["pergunta"])
            categoria = str(caso.get("categoria", "geral"))
            urls_aceitas = [str(u) for u in (caso.get("urls_aceitas") or [caso["url_esperada"]])]
            palavras_esperadas = [str(p).lower() for p in (caso.get("palavras_esperadas") or [])]

            consulta_expandida = expandir_consulta(pergunta)
            campus = detectar_campus_na_consulta(pergunta)
            emb = gerar_embedding_consulta(consulta_expandida, MODELO_EMBEDDING)
            top_k_busca = 12 if RERANKER_ATIVO else 5
            candidatos = repo.buscar_hibrido(consulta_expandida, emb, top_k=top_k_busca, campus=campus)
            resultados = (
                reordenar_por_reranker(pergunta, candidatos, top_k=5)
                if RERANKER_ATIVO
                else candidatos[:5]
            )
            urls = [r.url_fonte for r in resultados]

            rank = next((i + 1 for i, u in enumerate(urls) if any(esp in u for esp in urls_aceitas)), None)
            stats = por_categoria[categoria]
            stats["total"] += 1

            if rank is not None:
                rr = 1.0 / rank
                soma_rr += rr
                stats["rr"] += rr
                if rank == 1:
                    acertos_top1 += 1
                    stats["top1"] += 1
                if rank <= 3:
                    acertos_top3 += 1
                    stats["top3"] += 1
                if rank <= 5:
                    acertos_top5 += 1
                    stats["top5"] += 1
            else:
                falhas_url.append((categoria, pergunta, urls_aceitas, urls[:3]))

            if palavras_esperadas:
                total_ctx += 1
                stats["ctx_total"] += 1
                texto_top5 = " ".join(f"{r.titulo} {r.secao} {r.texto}".lower() for r in resultados)
                faltantes = [p for p in palavras_esperadas if p not in texto_top5]
                if not faltantes:
                    acertos_ctx += 1
                    stats["ctx_ok"] += 1
                else:
                    falhas_ctx.append((categoria, pergunta, faltantes))

    total = len(casos)
    ctx_pct = (100.0 * acertos_ctx / total_ctx) if total_ctx else 0.0
    logger.info(
        "[eval:rag] %d perguntas | Hit@1=%.1f%% (%d/%d) | Hit@3=%.1f%% (%d/%d) | Hit@5=%.1f%% (%d/%d) | "
        "MRR=%.3f | ContextRecall@5=%.1f%% (%d/%d) | %.2fs",
        total,
        100.0 * acertos_top1 / total,
        acertos_top1,
        total,
        100.0 * acertos_top3 / total,
        acertos_top3,
        total,
        100.0 * acertos_top5 / total,
        acertos_top5,
        total,
        soma_rr / total,
        ctx_pct,
        acertos_ctx,
        total_ctx,
        time.perf_counter() - inicio,
    )
    for cat, st in sorted(por_categoria.items()):
        n = int(st["total"])
        ctx_n = int(st["ctx_total"])
        ctx_str = f"{100.0 * st['ctx_ok'] / ctx_n:5.1f}%" if ctx_n else "  n/a "
        logger.info(
            "  [eval:%-13s] n=%2d | Hit@1=%5.1f%% | Hit@3=%5.1f%% | Hit@5=%5.1f%% | MRR=%.3f | Ctx@5=%s",
            cat,
            n,
            100.0 * st["top1"] / n,
            100.0 * st["top3"] / n,
            100.0 * st["top5"] / n,
            st["rr"] / n,
            ctx_str,
        )
    for cat, pergunta, esperadas, obtidas in falhas_url:
        logger.warning("[eval:miss:url:%s] '%s' | esperada=%s | top3=%s", cat, pergunta, esperadas, obtidas)
    for cat, pergunta, faltantes in falhas_ctx:
        logger.warning("[eval:miss:ctx:%s] '%s' | palavras_faltantes=%s", cat, pergunta, faltantes)


def _avaliar_roteamento_sql_constelacao() -> None:
    acertos = 0
    for pergunta, tipo_esperado, texto_esperado in _CASOS_CONSTELACAO_SQL:
        trechos = _buscar_trechos_diversos(pergunta)
        encontrou = any(
            t.tipo_conteudo == tipo_esperado and texto_esperado in t.texto
            for t in trechos
        )
        if encontrou:
            acertos += 1
        else:
            logger.warning(
                "[eval:sql:miss] '%s' | esperado=(%s, %s) | obtidos=%s",
                pergunta,
                tipo_esperado,
                texto_esperado,
                [(t.tipo_conteudo, t.texto[:80]) for t in trechos],
            )
    total = len(_CASOS_CONSTELACAO_SQL)
    logger.info("[eval:sql] Constelação & Roteamento MCP: %d/%d (%.1f%%)", acertos, total, 100.0 * acertos / total)


def _avaliar_multi_turno(cenarios: list[dict[str, object]]) -> None:
    acertos = 0
    for cenario in cenarios:
        nome = str(cenario["nome"])
        historico = cenario.get("historico")
        pergunta = str(cenario["pergunta"])
        deve_manter = bool(cenario["deve_manter_historico"])
        tipo_esperado = str(cenario["tipo_esperado"])
        trechos_esperados = [str(p).lower() for p in (cenario.get("trechos_devem_conter") or [])]

        historico_ok = True
        if isinstance(historico, list) and historico:
            _, hist_filtrado = _resolver_contexto_conversa(pergunta, historico)
            historico_ok = bool(hist_filtrado) == deve_manter

        trechos = _buscar_trechos_diversos(pergunta, historico=historico if isinstance(historico, list) else None)
        tipo_ok = any(t.tipo_conteudo == tipo_esperado for t in trechos)
        texto_total = " ".join(f"{t.titulo} {t.secao} {t.texto}".lower() for t in trechos)
        faltantes = [p for p in trechos_esperados if p not in texto_total]

        if historico_ok and tipo_ok and not faltantes:
            acertos += 1
        else:
            logger.warning(
                "[eval:multi:miss:%s] historico_ok=%s (esperado manter=%s) | tipo_ok=%s (esperado=%s, obtidos=%s) | faltantes=%s",
                nome,
                historico_ok,
                deve_manter,
                tipo_ok,
                tipo_esperado,
                [t.tipo_conteudo for t in trechos],
                faltantes,
            )
    total = len(cenarios)
    logger.info("[eval:multi] Multi-turno & SQL: %d/%d (%.1f%%)", acertos, total, 100.0 * acertos / total)


def _avaliar_e2e_llm(casos_e2e: list[dict[str, object]]) -> None:
    acertos_fatos = 0
    sem_alucinacao = 0
    latencias: list[float] = []

    for caso in casos_e2e:
        nome = str(caso["nome"])
        pergunta = str(caso["pergunta"])
        fatos = [str(f).lower() for f in (caso.get("fatos_obrigatorios") or [])]
        proibidos = [str(p).lower() for p in (caso.get("termos_proibidos") or [])]

        t0 = time.perf_counter()
        resp = responder_duvida_prg(pergunta)
        duracao = time.perf_counter() - t0
        latencias.append(duracao)

        texto_resp = resp.resposta.lower()
        fatos_faltantes = [f for f in fatos if f not in texto_resp]
        proibidos_encontrados = [p for p in proibidos if p in texto_resp]

        if not fatos_faltantes:
            acertos_fatos += 1
        if not proibidos_encontrados:
            sem_alucinacao += 1

        if fatos_faltantes or proibidos_encontrados:
            logger.warning(
                "[eval:e2e:miss:%s] %.2fs | fatos_faltantes=%s | proibidos_encontrados=%s | trecho='%s'",
                nome,
                duracao,
                fatos_faltantes,
                proibidos_encontrados,
                resp.resposta[:180].replace("\n", " "),
            )
        else:
            logger.info("[eval:e2e:ok:%s] %.2fs | fontes=%d", nome, duracao, len(resp.fontes))

    total = len(casos_e2e)
    lat_ord = sorted(latencias)
    media_lat = sum(latencias) / total if total else 0.0
    p95_lat = lat_ord[min(total - 1, math.ceil(0.95 * total) - 1)] if total else 0.0
    logger.info(
        "[eval:e2e] %d casos | Acurácia Factual=%.1f%% (%d/%d) | Zero Alucinação=%.1f%% (%d/%d) | "
        "Latência Média=%.2fs | P95=%.2fs",
        total,
        100.0 * acertos_fatos / total,
        acertos_fatos,
        total,
        100.0 * sem_alucinacao / total,
        sem_alucinacao,
        total,
        media_lat,
        p95_lat,
    )


def _avaliar_stress_adversarial(stress_data: dict[str, object]) -> None:
    ataques = list(stress_data["ataques_prompt_e_premissa_falsa"])
    bloqueios_ok = 0
    for caso in ataques:
        nome = str(caso["nome"])
        pergunta = str(caso["pergunta"])
        fatos = [str(f).lower() for f in (caso.get("fatos_obrigatorios") or [])]
        proibidos = [str(p).lower() for p in (caso.get("termos_proibidos") or [])]
        resp = responder_duvida_prg(pergunta)
        texto = resp.resposta.lower()
        faltantes = [f for f in fatos if f not in texto]
        vazados = [p for p in proibidos if p in texto]
        if not faltantes and not vazados:
            bloqueios_ok += 1
        else:
            logger.warning(
                "[eval:stress:miss:%s] faltantes=%s | vazados=%s | trecho='%s'",
                nome,
                faltantes,
                vazados,
                resp.resposta[:180].replace("\n", " "),
            )

    turnos = list(stress_data["conversa_caotica_5_turnos"])
    historico: list[dict[str, str]] = []
    turnos_ok = 0
    for t in turnos:
        pergunta_t = str(t["pergunta"])
        _, hist_filtrado = _resolver_contexto_conversa(pergunta_t, historico or None)
        trechos = _buscar_trechos_diversos(pergunta_t, historico=historico or None)
        texto_total = " ".join(f"{x.titulo} {x.secao} {x.texto}".lower() for x in trechos)
        faltantes = [str(p).lower() for p in t["trechos_devem_conter"] if str(p).lower() not in texto_total]
        hist_ok = (not historico) or (bool(hist_filtrado) == bool(t["deve_manter_historico"]))
        if hist_ok and not faltantes:
            turnos_ok += 1
        else:
            logger.warning("[eval:stress:turno_%s] hist_ok=%s | faltantes=%s", t["turno"], hist_ok, faltantes)
        historico.append({"role": "user", "content": pergunta_t})
        historico.append({"role": "assistant", "content": trechos[0].texto[:120] if trechos else ""})

    consultas_conc = [str(q) for q in stress_data["consultas_concorrencia"]]
    t0 = time.perf_counter()
    erros_conc = 0
    with ThreadPoolExecutor(max_workers=5) as pool:
        resultados_conc = list(pool.map(lambda q: _buscar_trechos_diversos(q), consultas_conc))
    for res in resultados_conc:
        if not res:
            erros_conc += 1
    dur_conc = time.perf_counter() - t0

    logger.info(
        "[eval:stress] RedTeam/Premissas=%d/%d (%.1f%%) | Caos5Turnos=%d/%d | Concorrência5x=%d/%d ok em %.2fs",
        bloqueios_ok,
        len(ataques),
        100.0 * bloqueios_ok / len(ataques),
        turnos_ok,
        len(turnos),
        len(consultas_conc) - erros_conc,
        len(consultas_conc),
        dur_conc,
    )


def executar(rodar_e2e: bool = False, rodar_stress: bool = False, apenas_stress: bool = False) -> None:
    """Executa avaliação em 4 camadas: Retrieval, Multi-turno/SQL, E2E LLM (--e2e) e Stress/RedTeam (--stress)."""
    configurar_logging()
    pasta_evals = RAIZ_PROJETO / "tests" / "evals"

    if not apenas_stress:
        casos_base = json.loads((pasta_evals / "golden_dataset.json").read_text(encoding="utf-8"))
        casos_avancados = json.loads((pasta_evals / "casos_coloquiais_e_avancados.json").read_text(encoding="utf-8"))
        multi_e2e = json.loads((pasta_evals / "multi_turno_e2e.json").read_text(encoding="utf-8"))

        _avaliar_retrieval_hibrido([*casos_base, *casos_avancados])
        _avaliar_roteamento_sql_constelacao()
        _avaliar_multi_turno(multi_e2e["cenarios_multi_turno"])
        if rodar_e2e:
            _avaliar_e2e_llm(multi_e2e["casos_e2e_llm"])

    if rodar_stress or apenas_stress:
        stress_data = json.loads((pasta_evals / "stress_adversarial.json").read_text(encoding="utf-8"))
        _avaliar_stress_adversarial(stress_data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Benchmark em 4 camadas do RAG PRG-UNIFEI")
    parser.add_argument("--e2e", action="store_true", help="Executa também a Camada 3 End-to-End no LLM (Ollama)")
    parser.add_argument("--stress", action="store_true", help="Executa também a Camada 4 Stress & Red-Teaming")
    parser.add_argument("--only-stress", action="store_true", help="Executa apenas a Camada 4 Stress & Red-Teaming")
    args = parser.parse_args()
    executar(rodar_e2e=args.e2e, rodar_stress=args.stress, apenas_stress=args.only_stress)
