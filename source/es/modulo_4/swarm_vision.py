"""Módulo 4, patrón 4: Swarm, solo la visión general (el módulo 5 está dedicado por completo a él).

En Swarm no hay coordinador ni aristas. Cada especialista recibe una herramienta para pasar
el trabajo a otro (handoff_to_agent), y el camino surge de la tarea: quien tiene el turno decide
a quién pasarla, hasta que alguien responde sin pasarla adelante. Los límites (max_handoffs, timeouts)
son lo que impide que el trabajo siga saltando de uno a otro.

Ejecuta desde la carpeta source/es:
    python -m modulo_4.swarm_vision
"""

from strands import Agent
from strands.multiagent import Swarm

from comun.metricas import Cronometro, llamadas_al_modelo, medir
from comun.modelos import crear_modelo
from modulo_4.incidente import ESPECIALISTAS, TAREA, acierto, leer_alerta, runbook_leer


def main() -> None:
    triaje = Agent(
        name="triaje",
        model=crear_modelo(),
        system_prompt="Realizas la clasificación inicial de incidentes con la alerta y el runbook, y pasas la investigación "
        "a los analistas. Quien tenga la causa raíz con evidencias cierra la respuesta: severidad, causa y primera acción.",
        tools=[leer_alerta, runbook_leer],
        callback_handler=None,
    )
    analistas = [
        Agent(name=nombre, model=crear_modelo(), system_prompt=prompt, tools=herramientas, callback_handler=None)
        for nombre, (prompt, herramientas) in ESPECIALISTAS.items()
    ]
    enjambre = Swarm([triaje, *analistas], entry_point=triaje, max_handoffs=8, execution_timeout=300)

    with Cronometro() as tiempo:
        resultado = enjambre(TAREA)
    print("camino:", " → ".join(nodo.node_id for nodo in resultado.node_history))
    ultimo = resultado.node_history[-1].node_id
    texto = str(resultado.results[ultimo].result)
    print(f"\n{texto}\n\nacierto: {acierto(texto)}")
    print(medir("swarm", resultado, tiempo.segundos, llamadas=llamadas_al_modelo([triaje, *analistas])).linea())


if __name__ == "__main__":
    main()
