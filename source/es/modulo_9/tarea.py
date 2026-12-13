"""La tarea que evalúa Strands Evals: el agente de soporte con especialista en envíos.

Usa las versiones de subagentes/versiones.py. La variable VERSION elige cuál (por defecto C).
Es la misma tarea en el script y en la CLI:

    strands-evals run experimentos/soporte.json --task tarea:tarea ...
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI / "subagentes"))
sys.path.insert(0, str(AQUI.parent))

from comun.modelos import crear_modelo  # noqa: E402
from datos import Backend  # noqa: E402
from versiones import VERSIONES, costo  # noqa: E402

# Costo por caso, para quien quiera sumarlo después (nombre del caso -> métricas).
MEDIDAS: dict[str, dict] = {}


def construir(backend: Backend, contador: dict):
    version = os.environ.get("VERSION", "C").upper()
    return VERSIONES[version](backend, lambda rol: crear_modelo(max_tokens=2048), contador)


def tarea(caso) -> dict:
    backend = Backend()
    contador: dict = {}
    agente = construir(backend, contador)
    respuesta = str(agente(caso.input)).strip()
    MEDIDAS[caso.name] = costo(contador)
    return {"output": respuesta, "trajectory": list(backend.auditoria)}
