"""Módulo 6, ejercicio: dreaming, la organización de la memoria fuera de la sesión.

Un agente separado, sin las herramientas de observabilidad, lee las transcripciones de las rondas y la
carpeta de memoria y la reorganiza: junta notas repetidas, corrige las que la persona desmintió, separa
temas mezclados y deja el índice corto. No viene listo en Strands: es un agente común, con herramientas
de archivo, ejecutado en lote después de las sesiones.

Ejecútalo desde la carpeta source/es, después de las rondas 1 y 2 de memoria_archivos.py:
    python -m modulo_6.dreaming
"""

import json

from strands import Agent, tool

from comun.metricas import Cronometro, medir
from comun.modelos import crear_modelo
from modulo_6.memoria_archivos import (
    MEMORIA,
    TRANSCRIPCIONES,
    memoria_borrar,
    memoria_escribir,
    memoria_indice,
    memoria_leer,
    mostrar_memoria,
)

PROMPT = """Te encargas de la memoria del asistente de guardia, entre una guardia y otra.

La memoria es una carpeta de archivos Markdown con un índice. El asistente la lee al comienzo de
cada tarea, por lo que debe ser corta, correcta y fácil de encontrar. Tu trabajo:

1. Lee el índice, todos los archivos de la memoria y las transcripciones de las conversaciones recientes.
2. Corrige lo que las transcripciones desmientan. Una corrección de la persona vale más que una nota antigua.
3. Junta las notas repetidas en un solo archivo, por tema, y elimina los archivos que queden vacíos.
4. Separa los temas mezclados: cada archivo trata un solo tema, con un nombre que indique cuál.
5. Conserva solo lo que sirva para trabajos futuros: reglas del equipo, preferencias, contactos y
   lecciones de incidentes. No guardes el paso a paso de una investigación.
6. Mantén el índice con una línea corta por archivo.

Al final, di en pocas líneas qué cambió y por qué."""


@tool
def listar_transcripciones() -> list[str]:
    """Enumera las transcripciones disponibles, de la más antigua a la más reciente."""
    return sorted(p.stem for p in TRANSCRIPCIONES.glob("*.json"))


@tool
def leer_transcripcion(nombre: str) -> str:
    """Lee una transcripción: las intervenciones de la persona y del asistente y las herramientas que llamó.

    Los resultados de las herramientas de observabilidad quedan fuera, para que la lectura sea breve.

    Args:
        nombre: Nombre de la transcripción, como lo devuelve listar_transcripciones, por ejemplo ronda-1.
    """
    mensajes = json.loads((TRANSCRIPCIONES / f"{nombre}.json").read_text(encoding="utf-8"))
    lineas = []
    for mensaje in mensajes:
        for bloque in mensaje["content"]:
            if "text" in bloque and bloque["text"].strip():
                lineas.append(f"[{mensaje['role']}] {bloque['text'].strip()}")
            elif "toolUse" in bloque:
                uso = bloque["toolUse"]
                lineas.append(f"[herramienta] {uso['name']} {json.dumps(uso.get('input', {}), ensure_ascii=False)[:300]}")
    return "\n".join(lineas)


def main() -> None:
    print("Memoria antes:")
    mostrar_memoria()
    agente = Agent(
        name="dreaming",
        model=crear_modelo(),
        system_prompt=PROMPT,
        tools=[memoria_indice, memoria_leer, memoria_escribir, memoria_borrar, listar_transcripciones, leer_transcripcion],
        callback_handler=None,
    )
    with Cronometro() as c:
        resultado = agente("Organiza la memoria con base en las transcripciones recientes.")
    print(f"\n{str(resultado).strip()}\n")
    print(medir("dreaming", resultado, c.segundos).linea())
    print("\nMemoria después:")
    mostrar_memoria()
    for camino in sorted(MEMORIA.glob("*.md")):
        print(f"\n===== {camino.name}\n{camino.read_text(encoding='utf-8').strip()}")


if __name__ == "__main__":
    main()
