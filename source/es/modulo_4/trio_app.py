"""Módulo 4, Ejercicio: planificador, generador y evaluador como un Graph.

    planificador ── generador ── evaluador ──┐
                     ▲                       │ reprobado
                     └───────────────────────┘

Quien construye no es quien juzga: el evaluador es otro agente, con instrucciones de desconfiar.
La arista del evaluador de vuelta al generador solo se sigue si el veredicto es REPROBADO. Los
límites de ejecuciones y de tiempo garantizan que el bucle termine.

La app queda en modulo_4/salida/app: index.html (la pantalla), tareas.js (la lógica, que se ejecuta en el
navegador y en Node) y tareas.test.js (las pruebas, con node:test). Se necesita Node.js.

Ejecútalo desde la carpeta source/es:
    python -m modulo_4.trio_app
Después abre modulo_4/salida/app/index.html en el navegador.
"""

import shutil
import subprocess
from pathlib import Path

from strands import Agent, tool
from strands.multiagent import GraphBuilder

from comun.metricas import Cronometro, llamadas_al_modelo, medir
from comun.modelos import crear_modelo
from comun.pasos import MostrarPasos

APP = Path(__file__).resolve().parent / "salida" / "app"

PEDIDO = (
    "Una lista de tareas con tres funcionalidades: agregar una tarea, marcarla como completada y filtrar "
    "entre todas, abiertas y completadas. Las tareas se guardan en el navegador."
)


def _dentro_de_app(camino: str) -> Path:
    objetivo = (APP / camino).resolve()
    if APP.resolve() not in objetivo.parents:
        raise ValueError(f"{camino!r} sale de la carpeta de la app. Usa rutas relativas, como 'tareas.js'.")
    return objetivo


@tool
def escribir_archivo(camino: str, contenido: str) -> str:
    """Crea o reemplaza un archivo de la app.

    Args:
        ruta: Ruta relativa a la carpeta de la app, como "index.html" o "CONTRATO.md".
        contenido: El contenido completo del archivo.
    """
    objetivo = _dentro_de_app(camino)
    objetivo.parent.mkdir(parents=True, exist_ok=True)
    objetivo.write_text(contenido, encoding="utf-8")
    return f"{camino} guardado ({len(contenido)} caracteres)."


@tool
def leer_archivo(camino: str) -> str:
    """Lee un archivo de la app.

    Args:
        ruta: Ruta relativa a la carpeta de la app, como "tareas.js".
    """
    objetivo = _dentro_de_app(camino)
    if not objetivo.exists():
        raise ValueError(f"{camino!r} no existe. Archivos: {', '.join(_listar()) or 'ninguno'}.")
    return objetivo.read_text(encoding="utf-8")


@tool
def listar_archivos() -> list[str]:
    """Enumera los archivos de la app."""
    return _listar()


@tool
def ejecutar_pruebas() -> str:
    """Ejecuta las pruebas de la app con `node --test` y devuelve la salida, con la cantidad de pruebas aprobadas y reprobadas."""
    if not shutil.which("node"):
        raise RuntimeError("No se encontró Node.js. Instala Node 22 para ejecutar las pruebas.")
    proceso = subprocess.run(
        ["node", "--test"], cwd=APP, capture_output=True, text=True, encoding="utf-8", timeout=60
    )
    salida = (proceso.stdout + proceso.stderr).strip()
    return salida[-4000:] or f"node --test terminó con el código {proceso.returncode} y sin salida."


def _listar() -> list[str]:
    return sorted(str(p.relative_to(APP)).replace("\\", "/") for p in APP.rglob("*") if p.is_file())


PLANIFICADOR = """Eres el planificador. Convierte el pedido en una especificación de producto para una app web pequeña:
qué ve y hace la persona usuaria, cada funcionalidad con criterios de aceptación y los casos límite.
No decidas detalles técnicos de implementación, excepto esta estructura obligatoria:
index.html (la pantalla, sin dependencias externas), tareas.js (la lógica, en funciones puras que se ejecutan en el
navegador y en Node, exportadas con module.exports cuando exista) y tareas.test.js (pruebas con node:test).
Responde solo con la especificación, en un máximo de 40 líneas."""

GENERADOR = """Eres el generador. Construye la app a partir de la especificación en la carpeta de la app.
Antes de programar, escribe CONTRATO.md: qué vas a entregar y cómo puede el evaluador verificar cada elemento.
Después escribe index.html, tareas.js y tareas.test.js, ejecuta las pruebas y corrige hasta que pasen.
Si recibes una evaluación reprobada, corrige cada punto de esta y actualiza el contrato.
Termina con un resumen de hasta 5 líneas de lo que hiciste."""

EVALUADOR = """Eres el evaluador y eres escéptico: el generador tiende a creer que terminó antes de tiempo.
Lee la especificación, el CONTRATO.md y todos los archivos, ejecuta las pruebas y verifica cada elemento del contrato
en el código. Da una calificación de 1 a 5 en cada criterio:
- funcionalidad: las tres funcionalidades funcionan, y las pruebas pasan y realmente las cubren;
- profundidad: casos límite de la especificación (tarea vacía o con solo espacios, persistencia al recargar);
- diseño: la pantalla es clara, con estados visibles (filtro activo, tarea completada, lista vacía);
- código: legible, sin duplicación, lógica separada de la pantalla.
El mínimo es 4 en todos. Por debajo de eso, enumera qué se debe corregir, de forma específica y verificable.
No apruebes por una buena impresión: si no lo verificaste, no cuenta. Un comportamiento de la especificación sin una prueba
automatizada que lo demuestre, incluida la persistencia (simula localStorage en la prueba), vale como máximo 3
en su criterio: una limitación que tú mismo anotaste no puede convertirse en aprobación.
Termina con una línea exactamente así: VEREDICTO: APROBADO o VEREDICTO: REPROBADO"""


def reprobado(estado) -> bool:
    """Condición de la arista evaluador → generador: solo continúa si el último veredicto fue REPROBADO."""
    resultado = estado.results.get("evaluador")
    return resultado is not None and "VEREDICTO: REPROBADO" in str(resultado.result).upper()


def main() -> None:
    if APP.exists():
        shutil.rmtree(APP)
    APP.mkdir(parents=True)

    planificador = Agent(name="planificador", model=crear_modelo(), system_prompt=PLANIFICADOR, callback_handler=None)
    generador = Agent(
        name="generador",
        model=crear_modelo(max_tokens=16000),
        system_prompt=GENERADOR,
        tools=[escribir_archivo, leer_archivo, listar_archivos, ejecutar_pruebas],
        callback_handler=MostrarPasos(limite_entrada=80, mostrar_tiempo=True),
    )
    evaluador = Agent(
        name="evaluador",
        model=crear_modelo(),
        system_prompt=EVALUADOR,
        tools=[leer_archivo, listar_archivos, ejecutar_pruebas],
        callback_handler=MostrarPasos(limite_entrada=80, mostrar_tiempo=True),
    )

    constructor = GraphBuilder()
    constructor.add_node(planificador, "planificador")
    constructor.add_node(generador, "generador")
    constructor.add_node(evaluador, "evaluador")
    constructor.add_edge("planificador", "generador")
    constructor.add_edge("generador", "evaluador")
    constructor.add_edge("evaluador", "generador", condition=reprobado)
    constructor.set_entry_point("planificador")
    # Sin límites, un evaluador que nunca aprueba mantiene el bucle para siempre.
    constructor.set_max_node_executions(7)  # planificador + hasta 3 rondas de generador y evaluador
    constructor.set_execution_timeout(1500)
    constructor.set_node_timeout(600)
    grafo = constructor.build()

    with Cronometro() as tiempo:
        resultado = grafo(PEDIDO)

    print("\n\norden de ejecución:", " → ".join(nodo.node_id for nodo in resultado.execution_order))
    print("situación del grafo:", resultado.status.value)
    rondas = sum(1 for nodo in resultado.execution_order if nodo.node_id == "evaluador")
    print(f"rondas de evaluación: {rondas}")
    print("archivos:", ", ".join(_listar()))
    print(medir("trio", resultado, tiempo.segundos, llamadas=llamadas_al_modelo([planificador, generador, evaluador])).linea())


if __name__ == "__main__":
    main()
