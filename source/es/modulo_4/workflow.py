"""Módulo 4, patrón 2: workflow en el propio código.

Cuando los pasos son conocidos y el orden es fijo, no necesitas un framework multiagente:
es Python llamando agentes, uno después de otro, y pasando el texto adelante. Es el patrón más
barato y fácil de depurar. El precio es la rigidez: un caso que requiere otro camino no cabe.

Ejecuta desde la carpeta source/es:
    python -m modulo_4.workflow
"""

from strands import Agent

from comun.metricas import Cronometro, Medida
from comun.modelos import crear_modelo
from modulo_4.incidente import ESPECIALISTAS, TAREA, acierto, leer_alerta, runbook_leer


def agente(prompt: str, herramientas: list) -> Agent:
    return Agent(model=crear_modelo(), system_prompt=prompt, tools=herramientas, callback_handler=None)


def main() -> None:
    usados = []
    with Cronometro() as tiempo:
        # Paso 1: triaje, con la alerta y el runbook.
        triaje = agente("Realizas el triaje de incidentes. Sé breve.", [leer_alerta, runbook_leer])
        usados.append(triaje)
        resumen = str(triaje(f"{TAREA}\nPor ahora, solo resume el síntoma, la hora de inicio y la severidad."))
        print(f"[triaje]\n{resumen}\n")

        # Paso 2: cada especialista, en secuencia, con el resumen del triaje.
        hallazgos = []
        for nombre, (prompt, herramientas) in ESPECIALISTAS.items():
            especialista = agente(prompt, herramientas)
            usados.append(especialista)
            hallazgo = str(especialista(f"Incidente:\n{resumen}"))
            hallazgos.append(f"{nombre}:\n{hallazgo}")
            print(f"[{nombre}]\n{hallazgo}\n")

        # Paso 3: diagnóstico, reuniendo todo.
        diagnostico = agente("Cierras diagnósticos de incidentes. Sé breve.", [])
        usados.append(diagnostico)
        final = str(diagnostico(f"{TAREA}\n\nTriaje:\n{resumen}\n\nHallazgos:\n" + "\n\n".join(hallazgos)))
    print(f"[diagnóstico]\n{final}\n")
    print(f"acierto: {acierto(final)}")
    entrada = sum(a.event_loop_metrics.accumulated_usage["inputTokens"] for a in usados)
    salida = sum(a.event_loop_metrics.accumulated_usage["outputTokens"] for a in usados)
    llamadas = sum(a.event_loop_metrics.cycle_count for a in usados)
    print(Medida("workflow", llamadas, entrada, salida, tiempo.segundos).linea())


if __name__ == "__main__":
    main()
