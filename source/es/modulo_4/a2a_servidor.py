"""Módulo 4, patrón 5: A2A, el lado del servidor.

Imagina que el historial de despliegues pertenece a otro equipo, que mantiene su propio agente. Con el
protocolo Agent-to-Agent, ese equipo publica el agente como un servicio HTTP, con una tarjeta
del agente (agent card) que indica el nombre, la descripción y las habilidades. Quien lo usa no ve el prompt, el
modelo ni las herramientas: solo envía mensajes y recibe respuestas.

Ejecútalo desde la carpeta source/es, en una terminal, y déjalo abierto:
    python -m modulo_4.a2a_servidor
La tarjeta está en http://127.0.0.1:9000/.well-known/agent-card.json
"""

import logging

from strands import Agent
from strands.multiagent.a2a import A2AServer

from comun.modelos import crear_modelo
from modulo_4.incidente import ESPECIALISTAS

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def crear_analista(_contexto: str | None = None) -> Agent:
    """Crea un analista nuevo para cada conversación (contexto) A2A."""
    prompt, herramientas = ESPECIALISTAS["analista_cambios"]
    return Agent(
        name="analista_cambios",
        description="Analiza despliegues y cambios recientes en la configuración de la tienda, e indica cuáles coinciden con un síntoma.",
        model=crear_modelo(),
        system_prompt=prompt,
        tools=herramientas,
        callback_handler=None,
    )


if __name__ == "__main__":
    # agent_factory crea un agente por contexto: las conversaciones de clientes diferentes no se mezclan.
    servidor = A2AServer(agent_factory=crear_analista, host="127.0.0.1", port=9000)
    servidor.serve()
