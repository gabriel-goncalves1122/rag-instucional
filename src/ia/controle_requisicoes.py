from __future__ import annotations

import asyncio
from collections import defaultdict, deque
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
import time


def validar_payload_chat(
    pergunta: object,
    historico: object = None,
    max_chars_pergunta: int = 500,
    max_turnos: int = 6,
    max_chars_turno: int = 1200,
) -> tuple[str, list[dict[str, str]] | None]:
    """Valida e sanitiza pergunta e histórico recebidos na API HTTP de chat."""
    texto = str(pergunta or "").strip()
    if not texto:
        raise ValueError("A pergunta não pode ser vazia.")
    if len(texto) > max_chars_pergunta:
        raise ValueError(f"A pergunta excede o limite de {max_chars_pergunta} caracteres.")

    if not historico:
        return texto, None
    if not isinstance(historico, list):
        raise ValueError("O histórico deve ser uma lista de mensagens.")

    sanitizado: list[dict[str, str]] = []
    for item in historico[-max_turnos:]:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role", "")).strip()
        content = str(item.get("content", "")).strip()[:max_chars_turno]
        if role in {"user", "assistant"} and content:
            sanitizado.append({"role": role, "content": content})
    return texto, sanitizado or None


class ControladorTaxaIP:
    """Rate limiter sliding-window em memória por IP para proteger o backend contra rajadas."""

    def __init__(
        self,
        limite_por_minuto: int = 12,
        limite_por_hora: int = 60,
        relogio: Callable[[], float] = time.monotonic,
    ) -> None:
        self._limite_minuto = max(1, limite_por_minuto)
        self._limite_hora = max(self._limite_minuto, limite_por_hora)
        self._relogio = relogio
        self._acessos: dict[str, deque[float]] = defaultdict(deque)

    def permitir(self, ip: str) -> tuple[bool, int]:
        """Verifica se o IP pode enviar nova requisição; retorna (permitido, retry_after_seg)."""
        agora = self._relogio()
        if len(self._acessos) > 1000:
            vazios = [k for k, v in self._acessos.items() if not v or agora - v[-1] > 3600.0]
            for k in vazios:
                del self._acessos[k]
        janela = self._acessos[ip or "desconhecido"]
        while janela and agora - janela[0] > 3600.0:
            janela.popleft()

        if len(janela) >= self._limite_hora:
            espera = max(1, int(3600.0 - (agora - janela[0])) + 1)
            return False, espera

        recentes_minuto = sum(1 for ts in janela if agora - ts <= 60.0)
        if recentes_minuto >= self._limite_minuto:
            primeiro_min = next(ts for ts in janela if agora - ts <= 60.0)
            espera = max(1, int(60.0 - (agora - primeiro_min)) + 1)
            return False, espera

        janela.append(agora)
        return True, 0


class FilaLotadaErro(Exception):
    """Exceção levantada quando a fila de geração na GPU atinge o limite máximo."""


class ControladorFilaLLM:
    """Controla concorrência e fila máxima antes de acionar a GPU (Ollama)."""

    def __init__(self, max_concorrentes: int = 1, max_espera: int = 4) -> None:
        self._semaforo = asyncio.Semaphore(max(1, max_concorrentes))
        self._max_concorrentes = max(1, max_concorrentes)
        self._max_espera = max(0, max_espera)
        self._em_execucao = 0
        self._aguardando = 0

    def status(self) -> dict[str, int]:
        """Retorna métricas instantâneas da fila de geração para /health."""
        return {
            "em_execucao": self._em_execucao,
            "aguardando": self._aguardando,
            "capacidade_fila": self._max_espera,
        }

    @asynccontextmanager
    async def slot(self, timeout_espera: float = 15.0) -> AsyncIterator[None]:
        """Reserva vaga na fila da GPU; rejeita com FilaLotadaErro se exceder o limite."""
        if self._em_execucao >= self._max_concorrentes and self._aguardando >= self._max_espera:
            raise FilaLotadaErro("Assistente com alta demanda no momento. Tente novamente em instantes.")

        self._aguardando += 1
        adquirido = False
        try:
            await asyncio.wait_for(self._semaforo.acquire(), timeout=timeout_espera)
            adquirido = True
            self._aguardando -= 1
            self._em_execucao += 1
            yield
        except TimeoutError as erro:
            raise FilaLotadaErro("Tempo de espera na fila excedido. Tente novamente em instantes.") from erro
        finally:
            if adquirido:
                self._em_execucao -= 1
                self._semaforo.release()
            else:
                self._aguardando = max(0, self._aguardando - 1)
