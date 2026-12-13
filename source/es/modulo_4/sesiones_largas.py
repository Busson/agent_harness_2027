"""Módulo 4, ejercicio: agentes de larga duración entre sesiones.

Cada sesión comienza sin recordar las anteriores. Lo que conecta una con otra son archivos en la carpeta
del proyecto: la lista de funcionalidades en JSON, la nota de progreso y git.

  iniciar  el agente inicializador, con un prompt propio, prepara el proyecto: copia la app de
           trio_app.py, escribe funcionalidades.json (todas reprobadas), progreso.md, el script
           de inicialización y hace el primer commit.
  sesion   el agente de código hace UNA funcionalidad: se orienta por los archivos, implementa,
           prueba, marca "passes": true y deja un commit y una nota. Un GoalLoop verifica el resultado
           leyendo los archivos y devuelve el motivo si la sesión no cumplió lo acordado.

Son dos configuraciones del mismo create_harness, sin memoria ni sesión guardada: a propósito,
el único vínculo entre las sesiones es lo que quedó escrito en el proyecto.

Ejecuta desde la carpeta source/es, después de trio_app.py:
    python -m modulo_4.sesiones_largas iniciar
    python -m modulo_4.sesiones_largas sesion
    python -m modulo_4.sesiones_largas sesion
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from strands.vended_plugins.goal import GoalLoop
from strands_harness import create_harness

from comun.metricas import Cronometro, medir
from comun.modelos import nombre_del_modelo
from comun.pasos import MostrarPasos

SALIDA = Path(__file__).resolve().parent / "salida"
PROYECTO = SALIDA / "proyecto"
LISTA = PROYECTO / "funcionalidades.json"

OBJETIVO = (
    "Evolucionar la app de lista de tareas que está en esta carpeta. Además de agregar, completar y filtrar, "
    "debe permitir editar el texto de una tarea, mostrar cuántas tareas están abiertas y "
    "limpiar de una sola vez las completadas."
)

INICIALIZADOR = """Preparas un proyecto para que otro agente lo desarrolle en varias sesiones; ese agente no va a
recordar nada entre una sesión y otra. Prepara la carpeta actual:
1. funcionalidades.json: una lista de objetos {"id", "descripcion", "pasos_de_prueba", "passes"}, que cubra
   las funcionalidades que ya existen y las nuevas del objetivo, una por elemento, con "passes": false en todas.
2. progreso.md: el estado del proyecto y cómo continuar.
3. Un script de inicialización que ejecute las pruebas (init.ps1 en Windows, init.sh en los demás sistemas).
4. git init y un primer commit con todo.
No implementes funcionalidades nuevas."""

CODIFICADOR = """Trabajas en un proyecto desarrollado en varias sesiones y no recuerdas las anteriores.
Comienza orientándote: lee el git log, el progreso.md y el funcionalidades.json, y ejecuta el script de inicialización.
Después haz UNA sola funcionalidad, la primera con "passes": false: impleméntala, escribe o ajusta sus pruebas
y pruébala de punta a punta. Solo entonces cambia su "passes" a true.
En funcionalidades.json, solo puedes cambiar el campo "passes": nunca borres, reescribas ni reordenes elementos.
Termina con una nota breve en progreso.md y un commit."""


def harness(instrucciones: str, plugins: list | None = None):
    return create_harness(
        model=nombre_del_modelo(),
        instructions=instrucciones,  # añade información al contrato del harness, en lugar de sustituirlo
        builtin_tools=["shell", "read", "write", "edit"],
        memory=False,
        session=False,
        skills=False,
        plugins=plugins or [],
        callback_handler=MostrarPasos(limite_entrada=120, mostrar_tiempo=True),
    )


def leer_lista() -> list[dict]:
    return json.loads(LISTA.read_text(encoding="utf-8")) if LISTA.exists() else []


def commits() -> int:
    salida = subprocess.run(["git", "rev-list", "--count", "HEAD"], cwd=PROYECTO, capture_output=True, text=True)
    return int(salida.stdout.strip() or 0) if salida.returncode == 0 else 0


def crear_validador(antes: list[dict], commits_antes: int):
    """Prepara la validación del GoalLoop: verifica en los archivos lo acordado con el agente de código."""

    def sin_passes(lista: list[dict]) -> list[dict]:
        return [{k: v for k, v in item.items() if k != "passes"} for item in lista]

    def validar(respuesta, agente) -> bool | dict:
        try:
            despues = leer_lista()
        except json.JSONDecodeError as error:
            return {"passed": False, "feedback": f"funcionalidades.json no es un JSON válido: {error}. Corrige el archivo."}
        problemas = []
        if sin_passes(despues) != sin_passes(antes):
            problemas.append("funcionalidades.json cambió más allá del campo passes; restaura los elementos tal como estaban")
        nuevas = sum(i["passes"] for i in despues) - sum(i["passes"] for i in antes)
        if nuevas != 1:
            problemas.append(f"{nuevas} funcionalidades pasaron a true en esta sesión; lo acordado es exactamente 1")
        if commits() <= commits_antes:
            problemas.append("no hay un commit nuevo; haz el commit del trabajo de la sesión")
        return True if not problemas else {"passed": False, "feedback": "; ".join(problemas)}

    return validar


def iniciar() -> None:
    if PROYECTO.exists():
        shutil.rmtree(PROYECTO, onerror=lambda f, p, _: (os.chmod(p, 0o700), f(p)))  # .git contiene archivos de solo lectura
    app = SALIDA / "app"
    if app.exists():
        shutil.copytree(app, PROYECTO)
    else:
        PROYECTO.mkdir(parents=True)
        print("Aviso: modulo_4/salida/app no existe; el proyecto comienza vacío. Ejecuta antes trio_app.py.")
    os.chdir(PROYECTO)  # las herramientas del harness actúan en la carpeta actual
    agente = harness(INICIALIZADOR)
    with Cronometro() as tiempo:
        resultado = agente(f"Objetivo del proyecto: {OBJETIVO}")
    print("\n\n" + medir("inicializador", resultado, tiempo.segundos).linea())
    resumen()


def sesion() -> None:
    if not LISTA.exists():
        sys.exit("Ejecuta antes: python -m modulo_4.sesiones_largas iniciar")
    os.chdir(PROYECTO)
    validador = GoalLoop(goal=crear_validador(leer_lista(), commits()), max_attempts=3, timeout=900)
    agente = harness(CODIFICADOR, plugins=[validador])
    with Cronometro() as tiempo:
        resultado = agente("Continúa el proyecto.")
    final = validador.last_result(agente)
    print(f"\n\nGoalLoop: {'pasó' if final.passed else 'no pasó'} en {len(final.attempts)} intento(s)")
    for intento in final.attempts:
        if not intento.passed:
            print(f"  intento {intento.attempt} reprobado: {intento.feedback}")
    print(medir("sesión", resultado, tiempo.segundos).linea())
    resumen()


def resumen() -> None:
    lista = leer_lista()
    print(f"\nfuncionalidades: {sum(i['passes'] for i in lista)} de {len(lista)} aprobadas")
    for item in lista:
        print(f"  [{'x' if item['passes'] else ' '}] {item['id']}: {item['descripcion']}")
    log = subprocess.run(["git", "log", "--oneline"], cwd=PROYECTO, capture_output=True, text=True, encoding="utf-8")
    print("\nregistro de git:\n" + log.stdout)


if __name__ == "__main__":
    comando = sys.argv[1] if len(sys.argv) > 1 else ""
    if comando == "iniciar":
        iniciar()
    elif comando == "sesion":
        sesion()
    else:
        sys.exit("Usa: python -m modulo_4.sesiones_largas iniciar | sesion")
