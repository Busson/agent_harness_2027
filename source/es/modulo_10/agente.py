"""Módulo 10: el agente que va a producción.

Es la versión C del módulo 9 (atendente de tienda con la skill de entrega y la regla del
plazo dentro de la herramienta), ahora con tres cosas que producción exige:
- una sesión guardada fuera del proceso (session_manager), para que el harness no guarde estado;
- límites por solicitud (turnos y tokens), para que un bucle que no se detiene no se convierta en una cuenta alta;
- el costo de cada invocación, calculado a partir del uso de tokens.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI.parent / "modulo_9" / "subagentes"))

from strands import Agent  # noqa: E402
from strands.vended_plugins.skills import AgentSkills  # noqa: E402

from comun.modelos import crear_modelo  # noqa: E402
from datos import Backend  # noqa: E402
from herramientas import crear_herramientas  # noqa: E402
from versiones import CARPETA_SKILLS, PROMPT_SOPORTE_LOOP  # noqa: E402

# Precios por millón de tokens. VALORES DE EJEMPLO: reemplázalos por los de la tabla de tu proveedor.
PRECIO_ENTRADA = float(os.environ.get("PRECIO_ENTRADA_USD_POR_MILLON", "1.00"))
PRECIO_SALIDA = float(os.environ.get("PRECIO_SALIDA_USD_POR_MILLON", "4.00"))

# Límites de una solicitud. Se comprueban antes de cada turno: el bucle se detiene con
# stop_reason "limit_turns" o "limit_total_tokens", sin excepciones.
LIMITES = {"turns": int(os.environ.get("LIMITE_TURNOS", "8")),
           "total_tokens": int(os.environ.get("LIMITE_TOKENS", "30000"))}


def costo_usd(tokens_entrada: int, tokens_salida: int) -> float:
    return tokens_entrada / 1e6 * PRECIO_ENTRADA + tokens_salida / 1e6 * PRECIO_SALIDA


def uso(resultado) -> dict:
    """Tokens y costo de una invocación (incluye llamadas anidadas de la misma solicitud)."""
    u = resultado.invocation_context.usage
    entrada, salida = u.get("inputTokens", 0), u.get("outputTokens", 0)
    return {"llamadas": u.get("turns_taken", 0), "tokens_entrada": entrada, "tokens_salida": salida,
            "costo_usd": round(costo_usd(entrada, salida), 6), "stop_reason": resultado.stop_reason}


def crear_agente(backend: Backend | None = None, session_manager=None, herramientas_extra=(),
                 trace_attributes: dict | None = None) -> Agent:
    herramientas = crear_herramientas(backend or Backend(), pedido_muestra_prevision=False)
    return Agent(
        name="soporte",
        model=crear_modelo(max_tokens=2048),
        system_prompt=PROMPT_SOPORTE_LOOP,
        tools=[*herramientas, *herramientas_extra],
        plugins=[AgentSkills(skills=str(CARPETA_SKILLS))],
        session_manager=session_manager,
        trace_attributes=trace_attributes or {},
        callback_handler=None,
    )
