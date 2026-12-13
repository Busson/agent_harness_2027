"""Módulo 4, patrón 1: agentes como herramientas.

Un coordinador recibe la tarea y decide a qué especialistas llamar, en qué orden y cuántas
veces. Cada especialista es un Agent completo, con su propio prompt y herramientas, envuelto
por as_tool(): para el coordinador, es solo una herramienta más.

El camino no está escrito en ningún lugar: el modelo del coordinador lo elige.

Ejecútalo desde la carpeta source/es:
    python -m modulo_4.agentes_como_herramientas
"""

from strands import Agent

from comun.metricas import Cronometro, medir
from comun.modelos import crear_modelo
from comun.pasos import MostrarPasos
from modulo_4.incidente import ESPECIALISTAS, TAREA, acierto, leer_alerta, runbook_leer

COORDINADOR = """Coordina la respuesta a incidentes de una tienda en línea.
Lee la alerta y el runbook, consulta a los especialistas que necesites y cierra con:
severidad, causa raíz con evidencias y la primera acción recomendada. Sé breve."""


def crear_especialista(nombre: str) -> Agent:
    prompt, herramientas = ESPECIALISTAS[nombre]
    return Agent(
        name=nombre,
        # La descripción es lo que el coordinador lee para decidir cuándo llamar a este especialista.
        description=prompt.split(".")[0] + ".",
        model=crear_modelo(),
        system_prompt=prompt,
        tools=herramientas,
        callback_handler=None,
    )


def crear_coordinador() -> Agent:
    especialistas = [crear_especialista(nombre).as_tool() for nombre in ESPECIALISTAS]
    return Agent(
        model=crear_modelo(),
        system_prompt=COORDINADOR,
        tools=[leer_alerta, runbook_leer, *especialistas],
        callback_handler=MostrarPasos(mostrar_tiempo=True),
    )


def resolver():
    """Ejecuta el patrón y devuelve (texto de la respuesta, medida)."""
    coordinador = crear_coordinador()
    with Cronometro() as tiempo:
        resultado = coordinador(TAREA)
    return str(resultado), medir("agentes como herramientas", resultado, tiempo.segundos)


if __name__ == "__main__":
    texto, medida = resolver()
    print(f"\n\nacierto: {acierto(texto)}")
    print(medida.linea())
