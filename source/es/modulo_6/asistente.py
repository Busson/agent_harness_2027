"""Módulo 6: el asistente de guardia usado en todos los ejemplos del módulo.

Es un solo agente, con las herramientas de observabilidad del incidente INC-4127 del módulo 4.
Cada ejemplo conecta una pieza diferente: sesión, gestión de contexto, límites o memoria.
"""

from pathlib import Path

from strands import Agent

from comun.modelos import crear_modelo
from modulo_4.incidente import (
    acierto,
    leer_alerta,
    deploys_listar,
    logs_buscar,
    metricas_consultar,
    runbook_leer,
)

CARPETA = Path(__file__).resolve().parent
SALIDA = CARPETA / "salida"

PROMPT = (
    "Eres el asistente de guardia de una tienda en línea. Ayuda a la persona de guardia a investigar "
    "incidentes con las herramientas de observabilidad. Responde en español, de forma directa, "
    "citando horarios, versiones y mensajes que respalden cada conclusión."
)

HERRAMIENTAS = [leer_alerta, runbook_leer, logs_buscar, metricas_consultar, deploys_listar]

TAREA = (
    "Investiga el incidente INC-4127. Indica la severidad según el runbook, la causa raíz con las evidencias "
    "(horarios, versiones, mensajes) y la primera acción recomendada."
)


def crear_asistente(herramientas=None, prompt: str = PROMPT, **extras) -> Agent:
    """El asistente de guardia. `extras` se pasa directamente a Agent (session_manager, plugins...)."""
    extras.setdefault("callback_handler", None)
    return Agent(
        name="asistente_de_guardia",
        agent_id="asistente_de_guardia",
        model=crear_modelo(),
        system_prompt=prompt,
        tools=HERRAMIENTAS if herramientas is None else herramientas,
        **extras,
    )


__all__ = ["HERRAMIENTAS", "PROMPT", "SALIDA", "TAREA", "acierto", "crear_asistente"]
