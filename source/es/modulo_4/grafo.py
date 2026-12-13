"""Módulo 4, patrón 3: Graph.

El camino se declara de antemano, como nodos y aristas:

    triaje ──┬── analista_logs ─────┐
              ├── analista_metricas ─┼── diagnostico
              └── analista_cambios ─┘

Los tres analistas no dependen unos de otros, por lo que se ejecutan en paralelo. Cada nodo recibe la
tarea original y la salida de los nodos de los que depende. Nadie decide el camino durante la
ejecución: es el mismo en cada iteración, excepto en las aristas condicionales (consulta trio_app.py).

Ejecútalo desde la carpeta source/es:
    python -m modulo_4.grafo
"""

from strands import Agent
from strands.multiagent import GraphBuilder

from comun.metricas import Cronometro, llamadas_al_modelo, medir
from comun.modelos import crear_modelo
from modulo_4.incidente import ESPECIALISTAS, TAREA, acierto, leer_alerta, runbook_leer


def crear_grafo():
    triaje = Agent(
        name="triaje",
        model=crear_modelo(),
        system_prompt="Realizas la clasificación inicial de incidentes. Lee la alerta y el runbook, y resume el síntoma, "
        "la hora de inicio y la severidad en un máximo de 6 líneas.",
        tools=[leer_alerta, runbook_leer],
        callback_handler=None,
    )
    analistas = [
        Agent(name=nombre, model=crear_modelo(), system_prompt=prompt, tools=herramientas, callback_handler=None)
        for nombre, (prompt, herramientas) in ESPECIALISTAS.items()
    ]
    diagnostico = Agent(
        name="diagnostico",
        model=crear_modelo(),
        system_prompt="Cierras diagnósticos de incidentes. Con la clasificación inicial y los hallazgos de los analistas, "
        "responde: severidad, causa raíz con evidencias y la primera acción recomendada. Sé breve.",
        callback_handler=None,
    )

    constructor = GraphBuilder()
    constructor.add_node(triaje, "triaje")
    for analista in analistas:
        constructor.add_node(analista, analista.name)
        constructor.add_edge("triaje", analista.name)
    constructor.add_node(diagnostico, "diagnostico")
    for analista in analistas:
        constructor.add_edge(analista.name, "diagnostico")
    constructor.set_entry_point("triaje")
    # Límites: un grafo sin bucle no los necesita, pero es una buena práctica.
    constructor.set_execution_timeout(300)
    constructor.set_max_node_executions(10)
    return constructor.build(), [triaje, *analistas, diagnostico]


def resolver():
    """Ejecuta el patrón y devuelve (texto de la respuesta, medida)."""
    grafo, agentes = crear_grafo()
    with Cronometro() as tiempo:
        resultado = grafo(TAREA)
    orden = " → ".join(nodo.node_id for nodo in resultado.execution_order)
    print(f"orden de ejecución: {orden}")
    texto = str(resultado.results["diagnostico"].result)
    return texto, medir("graph", resultado, tiempo.segundos, llamadas=llamadas_al_modelo(agentes))


if __name__ == "__main__":
    texto, medida = resolver()
    print(f"\n{texto}\n")
    print(f"acierto: {acierto(texto)}")
    print(medida.linea())
