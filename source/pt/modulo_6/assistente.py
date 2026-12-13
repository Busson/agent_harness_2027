"""Módulo 6: o assistente de plantão usado em todos os exemplos do módulo.

É um agente só, com as ferramentas de observabilidade do incidente INC-4127 do módulo 4.
Cada exemplo liga nele uma peça diferente: sessão, gestão de contexto, limites ou memória.
"""

from pathlib import Path

from strands import Agent

from comum.modelos import criar_modelo
from modulo_4.incidente import (
    acerto,
    alerta_ler,
    deploys_listar,
    logs_buscar,
    metricas_consultar,
    runbook_ler,
)

PASTA = Path(__file__).resolve().parent
SAIDA = PASTA / "saida"

PROMPT = (
    "Você é o assistente de plantão de uma loja online. Ajuda a pessoa de plantão a investigar "
    "incidentes com as ferramentas de observabilidade. Responda em português, direto ao ponto, "
    "citando horários, versões e mensagens que sustentam cada conclusão."
)

FERRAMENTAS = [alerta_ler, runbook_ler, logs_buscar, metricas_consultar, deploys_listar]

TAREFA = (
    "Investigue o incidente INC-4127. Diga a severidade pelo runbook, a causa raiz com as evidências "
    "(horários, versões, mensagens) e a primeira ação recomendada."
)


def criar_assistente(ferramentas=None, prompt: str = PROMPT, **extras) -> Agent:
    """O assistente de plantão. `extras` vai direto para o Agent (session_manager, plugins...)."""
    extras.setdefault("callback_handler", None)
    return Agent(
        name="assistente_plantao",
        agent_id="assistente_plantao",
        model=criar_modelo(),
        system_prompt=prompt,
        tools=FERRAMENTAS if ferramentas is None else ferramentas,
        **extras,
    )


__all__ = ["FERRAMENTAS", "PROMPT", "SAIDA", "TAREFA", "acerto", "criar_assistente"]
