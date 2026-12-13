"""Módulo 4, patrón 5: A2A, el lado del cliente.

El coordinador de agentes_como_herramientas.py, con un cambio: el analista de cambios ahora es
remoto, el de a2a_servidor.py. El A2AAgent lee la tarjeta del agente remoto y conversa con él
mediante el protocolo; aquí se convierte en una herramienta del coordinador.

Ejecútalo desde la carpeta source/es, con el servidor activo en otra terminal:
    python -m modulo_4.a2a_cliente
"""

import asyncio

from strands import Agent, tool
from strands.agent import A2AAgent

from comun.metricas import Cronometro, medir
from comun.modelos import crear_modelo
from comun.pasos import MostrarPasos
from modulo_4.agentes_como_herramientas import COORDINADOR, crear_especialista
from modulo_4.incidente import TAREA, acierto, leer_alerta, runbook_leer

remoto = A2AAgent(endpoint="http://127.0.0.1:9000")


@tool
async def analista_cambios(pregunta: str) -> str:
    """Pregunta al analista de cambios, un agente de otro equipo, mediante A2A. Conoce los despliegues y los
    cambios recientes de configuración, y dice cuáles coinciden con el síntoma.

    Args:
        pregunta: Qué investigar, con la hora de inicio del síntoma.
    """
    resultado = await remoto.invoke_async(pregunta)
    return str(resultado)


def main() -> None:
    tarjeta = asyncio.run(remoto.get_agent_card())  # la tarjeta indica quién es el agente remoto y qué hace
    print(f"Agente remoto: {tarjeta.name}: {tarjeta.description}\n")
    coordinador = Agent(
        model=crear_modelo(),
        system_prompt=COORDINADOR,
        tools=[
            leer_alerta,
            runbook_leer,
            crear_especialista("analista_logs").as_tool(),
            crear_especialista("analista_metricas").as_tool(),
            analista_cambios,
        ],
        callback_handler=MostrarPasos(mostrar_tiempo=True),
    )
    with Cronometro() as tiempo:
        resultado = coordinador(TAREA)
    print(f"\n\nacierto: {acierto(str(resultado))}")
    # Los tokens del agente remoto no se contabilizan: se ejecuta en el servidor, que pertenece a otro equipo.
    print(medir("coordinador + A2A", resultado, tiempo.segundos).linea())


if __name__ == "__main__":
    main()
