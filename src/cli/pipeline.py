import argparse
import logging
import time

from core.logging_config import configurar_logging

logger = logging.getLogger(__name__)

ETAPAS: tuple[str, ...] = ("bronze_html", "bronze_arquivos", "prata", "ouro")


def _executar_etapa(etapa: str) -> None:
    """Executa uma etapa específica com import lazy para isolamento de dependências."""
    if etapa == "bronze_html":
        from cli.coletar_bronze import executar as executar_bronze

        executar_bronze()
    elif etapa == "bronze_arquivos":
        from cli.coletar_arquivos import executar as executar_arquivos

        executar_arquivos()
    elif etapa == "prata":
        from cli.processar_prata import executar as executar_prata

        executar_prata()
    elif etapa == "ouro":
        from cli.construir_ouro import executar as executar_ouro

        executar_ouro()


def executar(a_partir_de: str = "bronze_html") -> None:
    """Orquestra o pipeline completo Medalhão (Bronze -> Prata -> Ouro) a partir de uma etapa."""
    configurar_logging()
    inicio = time.perf_counter()
    indice_inicial = ETAPAS.index(a_partir_de)
    etapas_alvo = ETAPAS[indice_inicial:]

    logger.info("Iniciando pipeline: etapas=%s", ", ".join(etapas_alvo))
    for etapa in etapas_alvo:
        logger.info(">>> Executando etapa: %s", etapa)
        _executar_etapa(etapa)

    logger.info("Pipeline completo concluído em %.2fs", time.perf_counter() - inicio)


def main() -> None:
    parser = argparse.ArgumentParser(description="Orquestrador do pipeline PRG/UNIFEI RAG.")
    parser.add_argument(
        "--a-partir-de",
        choices=ETAPAS,
        default="bronze_html",
        help="Etapa inicial para retomada do pipeline.",
    )
    args = parser.parse_args()
    executar(a_partir_de=args.a_partir_de)


if __name__ == "__main__":
    main()
