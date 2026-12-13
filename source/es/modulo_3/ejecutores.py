"""Módulo 3: ejecutores de herramientas, concurrente o secuencial.

Cuando el modelo solicita varias herramientas en la misma respuesta, el ejecutor decide cómo ejecutarlas.
El comportamiento predeterminado del Agent es ConcurrentToolExecutor, que las ejecuta todas al mismo tiempo. El
SequentialToolExecutor ejecuta una a la vez, en el orden solicitado: úsalo cuando una herramienta
depende del efecto de la anterior o cuando el sistema del otro lado no soporta el paralelismo.

Cada cotización tarda 2 segundos. El script hace la misma pregunta con los dos ejecutores.

Ejecútalo desde la carpeta source/es:
    python -m modulo_3.ejecutores
"""

import asyncio
from typing import Literal

from strands import Agent, tool
from strands.tools.executors import ConcurrentToolExecutor, SequentialToolExecutor

from comun.metricas import Cronometro, medir, tabla
from comun.modelos import crear_modelo
from comun.pasos import MostrarPasos

PRECIOS = {"Rápida": 42.9, "Económica": 27.5, "Expresa": 68.0}
PREGUNTA = "Cotiza el envío de una caja de 3 kg a Bahia con las tres transportadoras y di cuál es la más barata."


@tool
async def cotizar_flete(transportadora: Literal["Rápida", "Económica", "Expresa"], uf_destino: str, peso_kg: float) -> dict:
    """Cotiza el envío con una transportadora asociada. Cada cotización consulta su sistema y tarda.

    Args:
        transportadora: Transportadora que se consultará.
        uf_destino: Sigla del estado de destino, como "BA".
        peso_kg: Peso del paquete en kilogramos.
    """
    await asyncio.sleep(2)
    return {"transportadora": transportadora, "precio": round(PRECIOS[transportadora] + 3.1 * peso_kg, 2)}


def main() -> None:
    medidas = []
    for rotulo, executor in [("concurrente", ConcurrentToolExecutor()), ("secuencial", SequentialToolExecutor())]:
        agente = Agent(
            model=crear_modelo(), tools=[cotizar_flete], tool_executor=executor, callback_handler=MostrarPasos()
        )
        print(f"\n=== {rotulo}")
        with Cronometro() as tiempo:
            resultado = agente(PREGUNTA)
        print()
        medidas.append(medir(rotulo, resultado, tiempo.segundos))
    print()
    print(tabla(medidas))


if __name__ == "__main__":
    main()
