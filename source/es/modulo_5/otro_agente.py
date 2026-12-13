"""Módulo 5, ejercicio de Interoperable Context: el contexto del especialista de comunicación en un agente fuera de Swarm.

El especialista de comunicación de Swarm tiene dos piezas: las instrucciones, en el SKILL.md de la skill
comunicacion-de-incidente, y la herramienta status_publicar. Aquí, ambas pasan a un agente
diferente, montado por el Strands harness, sin reescribir nada:
  - la skill entra mediante los patrones de Agent Skills (skills=);
  - la herramienta entra mediante MCP (mcp_servers=), en el servidor_status.py.

Son dos de los patrones que la carta de Interoperable Context promete adoptar y extender.

El incidente es otro: el agente nunca ha visto el INC-4127 ni Swarm.

Ejecútalo desde la carpeta source/es:
    python -m modulo_5.otro_agente
"""

import sys
from pathlib import Path

from strands_harness import create_harness

from comun.modelos import nombre_del_modelo
from comun.pasos import MostrarPasos

CARPETA = Path(__file__).resolve().parent

INCIDENTE = """INC-4190, abierto el 2026-12-11 09:20. Desde las 09:12 la búsqueda de productos no devuelve resultados para
cerca de la mitad de las búsquedas. El equipo de búsqueda está reconstruyendo el índice; la previsión es de 40 minutos.
El catálogo y el checkout funcionan normalmente."""

agente = create_harness(
    model=nombre_del_modelo(),
    skills=str(CARPETA / "skills"),
    mcp_servers={"status": {"command": sys.executable, "args": ["-m", "modulo_5.servidor_status"], "cwd": str(CARPETA.parent)}},
    builtin_tools=[],  # solo la skill y MCP: nada de shell ni archivos
    memory=False,
    session=False,
    callback_handler=MostrarPasos(),
)


if __name__ == "__main__":
    print(f"Herramientas: {', '.join(sorted(agente.tool_names))}\n")
    agente(f"Avisa a los clientes sobre este incidente:\n{INCIDENTE}")
    print()
