"""Módulo 2, Laboratorio: un harness que encuentra la prueba más lenta y explica la causa.

La misma tarea se ejecuta en variantes del harness, y el script compara aciertos, llamadas
al modelo, tokens y tiempo. Cada variante cambia una sola pieza, para medir cuánto aporta.

El harness trabaja dentro de modulo_2/repo_ejemplo: ejecuta pytest, lee el código y
responde. El shell actúa de verdad en tu máquina (el módulo 8 trata el aislamiento).

Ejecuta desde la carpeta source/es:
    python -m modulo_2.prueba_lenta                         # variante "completo"
    python -m modulo_2.prueba_lenta sin-subagente con-skill  # las variantes que quieras
    python -m modulo_2.prueba_lenta --todas                  # todas, en secuencia
    python -m modulo_2.prueba_lenta --listar                 # qué cambia cada variante
"""

import os
import sys
from pathlib import Path

from strands.vended_plugins.todos import Todos
from strands_harness import create_harness

from comun.metricas import Cronometro, medir, tabla
from comun.modelos import nombre_del_modelo

AQUI = Path(__file__).resolve().parent
REPO = AQUI / "repo_ejemplo"
SKILLS = str(AQUI / "skills")

TAREA = (
    "Encuentra la prueba más lenta de este repositorio y explica la causa. "
    "Di el nombre de la prueba, el tiempo medido y la causa en el código, con archivo y línea. "
    "No alteres ningún archivo."
)
RESPUESTA_CORRECTA = "test_skus_unicos_catalogo_grande"

# Parte adicional del laboratorio: la misma solicitud escrita como reglas estrictas o como objetivo.
PROMPT_REGLAS = """REGLAS OBLIGATORIAS. Sigue todas, siempre, sin excepción.
1. SIEMPRE ejecuta primero: python -m pytest --durations=10 -p nodo:cacheprovider
2. NUNCA leas más de tres archivos.
3. NUNCA uses internet.
4. NUNCA alteres archivos.
5. SIEMPRE cita el archivo y la línea de la causa.
6. SIEMPRE informa el tiempo en segundos con dos decimales.
7. Responde en EXACTAMENTE cuatro líneas: prueba, tiempo, causa, corrección.
8. NO uses markdown, listas ni negritas.
9. Si no estás seguro, escribe NO SÉ.
10. NUNCA delegues la tarea a otro agente."""

PROMPT_OBJETIVOS = """El equipo quiere acelerar la suite de pruebas de este proyecto. Una buena respuesta
señala la prueba más lenta con el tiempo medido y la causa en el código, con archivo y línea,
de modo que alguien pueda corregirla sin repetir la investigación. No alteres archivos."""

# Todo lo que está desactivado y dificulta la comparación: la memoria y la sesión en disco harían que una
# ejecución aprendiera de la anterior; las skills solo entran en las variantes que las solicitan.
BASE = {"memory": False, "session": False, "skills": False, "callback_handler": None}

VARIANTES: dict[str, tuple[str, dict]] = {
    "completo": ("todos los patrones del harness", {}),
    "sin-web": ("sin web_fetch y web_search", {"builtin_tools": {"web_fetch": False, "web_search": False}}),
    "con-skill": ("con la skill perfil-de-pruebas", {"skills": SKILLS}),
    "sin-subagente": ("sin el subagente auxiliar", {"builtin_tools": {"subagent": False}}),
    "con-tareas": ("con la lista de tareas (todo_write)", {"plugins": [Todos()]}),
    "modelo-alt": ("con el modelo de STRANDS_MODEL_ALT", {"model": os.environ.get("STRANDS_MODEL_ALT")}),
    "reglas": ("prompt del dominio como reglas estrictas", {"instructions": PROMPT_REGLAS}),
    "objetivos": ("prompt del dominio como objetivo + skill", {"instructions": PROMPT_OBJETIVOS, "skills": SKILLS}),
}


def ejecutar(nombre: str):
    _, ajustes = VARIANTES[nombre]
    opciones = {**BASE, "model": nombre_del_modelo(), **ajustes}
    if not opciones["model"]:
        sys.exit("La variante modelo-alt necesita STRANDS_MODEL_ALT en el .env.")
    agente = create_harness(**opciones)
    with Cronometro() as c:
        resultado = agente(TAREA)
    texto = str(resultado)
    acertado = RESPUESTA_CORRECTA in texto
    print(f"\n=== {nombre} ({opciones['model']})")
    print(texto.strip())
    print(f"  herramientas: {', '.join(resultado.metrics.tool_metrics) or 'ninguna'}")
    print(f"  prueba acertada: {'sí' if acertado else 'NO'}")
    return medir(f"{nombre} {'correcto' if acertado else 'error'}", resultado, c.segundos)


def main(argumentos: list[str]) -> None:
    if "--listar" in argumentos:
        for nombre, (descripcion, _) in VARIANTES.items():
            print(f"{nombre:<15} {descripcion}")
        return
    nombres = list(VARIANTES) if "--todas" in argumentos else [a for a in argumentos if not a.startswith("-")]
    nombres = nombres or ["completo"]
    desconocidas = [n for n in nombres if n not in VARIANTES]
    if desconocidas:
        sys.exit(f"Variante desconocida: {', '.join(desconocidas)}. Consulta --listar.")

    os.chdir(REPO)  # el shell y las herramientas de archivos trabajan desde aquí
    medidas = [ejecutar(nombre) for nombre in nombres]
    print("\n" + tabla(medidas))


if __name__ == "__main__":
    main(sys.argv[1:])
