from __future__ import annotations

import logging
from pathlib import Path


from core.config import ARQUIVO_LOG


def configurar_logging(
    nivel: int = logging.INFO,
    arquivo_log: str | Path | None = ARQUIVO_LOG,
) -> None:
    """Inicializa handlers padrão de console (e arquivo opcional) com formato enxuto."""
    formato = "%(asctime)s | %(levelname)-5s | %(name)s | %(message)s"
    handlers: list[logging.Handler] = [logging.StreamHandler()]

    if arquivo_log is not None:
        caminho = Path(arquivo_log)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(caminho, encoding="utf-8"))

    logging.basicConfig(
        level=nivel,
        format=formato,
        datefmt="%H:%M:%S",
        handlers=handlers,
        force=True,
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
