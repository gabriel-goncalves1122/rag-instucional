import asyncio
import pytest

from ia.controle_requisicoes import (
    ControladorFilaLLM,
    ControladorTaxaIP,
    FilaLotadaErro,
    validar_payload_chat,
)


def test_validar_payload_chat() -> None:
    texto, hist = validar_payload_chat("  Como funciona o Seriado?  ", [{"role": "user", "content": "oi"}])
    assert texto == "Como funciona o Seriado?"
    assert hist == [{"role": "user", "content": "oi"}]

    with pytest.raises(ValueError, match="vazia"):
        validar_payload_chat("   ")

    with pytest.raises(ValueError, match="500"):
        validar_payload_chat("a" * 501)


def test_controlador_taxa_ip_bloqueia_e_expira() -> None:
    agora = {"t": 100.0}
    ctrl = ControladorTaxaIP(limite_por_minuto=2, limite_por_hora=4, relogio=lambda: agora["t"])

    assert ctrl.permitir("10.0.0.1") == (True, 0)
    assert ctrl.permitir("10.0.0.1") == (True, 0)
    permitido, espera = ctrl.permitir("10.0.0.1")
    assert permitido is False
    assert espera >= 1

    # Outro IP não é afetado
    assert ctrl.permitir("10.0.0.2") == (True, 0)

    # Após 61s, a janela de 1 minuto libera
    agora["t"] += 61.0
    assert ctrl.permitir("10.0.0.1") == (True, 0)


def test_controlador_fila_llm_limita_espera() -> None:
    async def _cenario() -> None:
        fila = ControladorFilaLLM(max_concorrentes=1, max_espera=0)
        entrou = asyncio.Event()
        liberar = asyncio.Event()

        async def _ocupar() -> None:
            async with fila.slot(timeout_espera=2.0):
                entrou.set()
                await liberar.wait()

        tarefa = asyncio.create_task(_ocupar())
        await entrou.wait()
        assert fila.status()["em_execucao"] == 1

        with pytest.raises(FilaLotadaErro):
            async with fila.slot(timeout_espera=0.1):
                pass

        liberar.set()
        await tarefa
        assert fila.status()["em_execucao"] == 0

    asyncio.run(_cenario())
