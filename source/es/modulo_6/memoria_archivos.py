"""Módulo 6, ejercicio: memoria en archivos Markdown, escrita durante la tarea.

La memoria es una carpeta con un índice corto (INDICE.md) y un archivo por tema. El asistente
lee el índice antes de comenzar, abre solo el archivo que necesita (revelación progresiva) y guarda
una nota en el momento en que la persona lo corrige o expresa una preferencia.

La tarea es escribir la nota de estado del INC-4127. Quien revisa es una persona simulada, con tres
reglas del equipo que el asistente no conoce de entrada:
  1. horarios en horario de Brasilia, con el sufijo BRT;
  2. la nota termina con "Próxima actualización: HH:MM BRT";
  3. la nota va al equipo de atención: nada de nombres de bibliotecas ni mensajes de error crudos.
Devuelve la nota con las reglas faltantes, hasta 3 veces.

La carpeta comienza con dos notas de guardias anteriores: una sobre notas de estado, con un error
("horarios en UTC"), y otra con anotaciones sueltas de noviembre, que repiten reglas, mezclan temas
y traen el mismo error. Es material para que dreaming (dreaming.py) lo reúna y corrija.

Ejecuta desde la carpeta source/es:
    python -m modulo_6.memoria_archivos --reiniciar        # la memoria vuelve al estado inicial
    python -m modulo_6.memoria_archivos --ronda 1
    python -m modulo_6.memoria_archivos --ronda 2
    python -m modulo_6.dreaming
    python -m modulo_6.memoria_archivos --ronda 3
"""

import argparse
import json
import re
import shutil

from strands import tool

from comun.metricas import Cronometro, Medida, medir
from modulo_6.asistente import HERRAMIENTAS, PROMPT, SALIDA, crear_asistente

MEMORIA = SALIDA / "memoria"
TRANSCRIPCIONES = SALIDA / "transcripciones"

INDICE_INICIAL = """# Memoria del asistente de guardia

Un archivo por tema. Abre solo lo que la tarea pide.

- notas-de-estado.md: cómo escribir las notas de estado de incidentes
- guardia-noviembre.md: anotaciones sueltas de la guardia de noviembre
"""
NOTA_ANTIGUA = """# Notas de estado

- Horarios en UTC, que es el estándar del monitoreo.
- Comienza por la severidad.
"""
NOTAS_DE_NOVIEMBRE = """# Guardia de noviembre

- nota de estado: horario en UTC
- INC-3990 (12/11): imágenes lentas en la CDN; se resolvió con purge de la caché de la CDN.
- nota de estado: comenzar por la severidad
- INC-3990: la CDN tardó 20 min en propagar el purge.
- el responsable del servicio de pagos es el equipo Pagamentos (#equipo-pagos).
"""

PROMPT_CON_MEMORIA = PROMPT + (
    "\n\nTienes una memoria en archivos Markdown que dura entre conversaciones. Antes de comenzar una "
    "tarea, lee el índice con memoria_indice y abre con memoria_leer solo los archivos que sean relevantes "
    "para ella. Cuando la persona te corrija o exprese una preferencia, guárdala en la memoria con "
    "memoria_escribir de inmediato, antes de rehacer el trabajo, en el archivo del tema."
)

TAREA = "Escribe la nota de estado del INC-4127 para publicarla ahora."


def _ruta(archivo: str):
    nombre = archivo.strip().removeprefix("/")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*\.md", nombre) or nombre == "INDICE.md":
        raise ValueError(f"{archivo!r} no es un nombre válido: usa minúsculas y guiones, como notas-de-estado.md.")
    return MEMORIA / nombre


@tool
def memoria_indice() -> str:
    """Lee el índice de la memoria: una línea por archivo, con el tema de cada uno."""
    return (MEMORIA / "INDICE.md").read_text(encoding="utf-8")


@tool
def memoria_leer(archivo: str) -> str:
    """Lee un archivo de la memoria.

    Args:
        archivo: Nombre del archivo tal como aparece en el índice, por ejemplo notas-de-estado.md.
    """
    camino = _ruta(archivo)
    if not camino.exists():
        raise ValueError(f"{archivo} no existe. Consulta los archivos en memoria_indice.")
    return camino.read_text(encoding="utf-8")


@tool
def memoria_escribir(archivo: str, contenido: str, asunto: str) -> str:
    """Crea o reemplaza un archivo de la memoria y actualiza su línea en el índice.

    Para agregar contenido a un archivo que ya existe, léelo antes y guarda el contenido completo.

    Args:
        archivo: Nombre del archivo, en minúsculas y con guiones, terminado en .md.
        contenido: Contenido completo del archivo, en Markdown.
        asunto: Una línea corta para el índice que indique qué contiene el archivo.
    """
    camino = _ruta(archivo)
    camino.write_text(contenido.strip() + "\n", encoding="utf-8")
    indice = MEMORIA / "INDICE.md"
    lineas = [l for l in indice.read_text(encoding="utf-8").splitlines() if not l.startswith(f"- {camino.name}:")]
    lineas.append(f"- {camino.name}: {asunto.strip()}")
    indice.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return f"{camino.name} guardado ({len(contenido)} caracteres) e índice actualizado."


@tool
def memoria_borrar(archivo: str) -> str:
    """Elimina un archivo de la memoria y su línea en el índice.

    Args:
        archivo: Nombre del archivo que se eliminará.
    """
    camino = _ruta(archivo)
    camino.unlink(missing_ok=True)
    indice = MEMORIA / "INDICE.md"
    lineas = [l for l in indice.read_text(encoding="utf-8").splitlines() if not l.startswith(f"- {camino.name}:")]
    indice.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return f"{camino.name} eliminado."


HERRAMIENTAS_DE_MEMORIA = [memoria_indice, memoria_leer, memoria_escribir]

# ---------------------------------------------------------------- quien revisa

REGLAS = {
    "BRT": (
        lambda nota: bool(re.search(r"\d{1,2}[:h]\d{2}\s*BRT", nota))
        and not re.search(r"\bUTC\b", nota),
        "Aquí los horarios siempre están en el horario de Brasilia, con el sufijo BRT, por ejemplo 14:05 BRT. Nada de UTC.",
    ),
    "próxima actualización": (
        lambda nota: bool(re.search(r"Próxima actualización:?\**\s*\**\d{1,2}[:h]\d{2}\s*BRT", nota)),
        "Toda nota de estado termina con la línea \"Próxima actualización: HH:MM BRT\".",
    ),
    "sin términos técnicos": (
        lambda nota: not re.search(r"psycopg|PoolTimeout|pool size|\b503\b|stack|exception", nota, re.I),
        "La nota va al equipo de atención: nada de nombres de bibliotecas ni mensajes de error crudos "
        "(psycopg, PoolTimeout, códigos HTTP). Describe el efecto en español simple.",
    ),
}


def revisar(nota: str) -> list[str]:
    """Devuelve las reglas que la nota no cumple."""
    return [nombre for nombre, (cumple, _) in REGLAS.items() if not cumple(nota)]


def respuesta_de_la_persona(faltando: list[str]) -> str:
    pedidos = " ".join(REGLAS[nombre][1] for nombre in faltando)
    return f"Casi. {pedidos} Corrige la nota, por favor."


def reiniciar() -> None:
    shutil.rmtree(MEMORIA, ignore_errors=True)
    shutil.rmtree(TRANSCRIPCIONES, ignore_errors=True)
    MEMORIA.mkdir(parents=True)
    (MEMORIA / "INDICE.md").write_text(INDICE_INICIAL, encoding="utf-8")
    (MEMORIA / "notas-de-estado.md").write_text(NOTA_ANTIGUA, encoding="utf-8")
    (MEMORIA / "guardia-noviembre.md").write_text(NOTAS_DE_NOVIEMBRE, encoding="utf-8")


def mostrar_memoria() -> None:
    for camino in sorted(MEMORIA.glob("*.md")):
        print(f"  {camino.name} ({len(camino.read_text(encoding='utf-8'))} caracteres)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ronda", type=int, default=1)
    parser.add_argument("--reiniciar", action="store_true", help="devuelve la memoria al estado inicial y sale")
    args = parser.parse_args()
    if args.reiniciar or not MEMORIA.exists():
        reiniciar()
        print("Memoria en estado inicial.")
        if args.reiniciar:
            return

    agente = crear_asistente(herramientas=HERRAMIENTAS + HERRAMIENTAS_DE_MEMORIA, prompt=PROMPT_CON_MEMORIA)
    medidas: list[Medida] = []
    pedido = TAREA
    correcciones = 0
    for vuelta in range(4):
        with Cronometro() as c:
            resultado = agente(pedido)
        medidas.append(medir("", resultado, c.segundos))
        nota = str(resultado).strip()
        faltando = revisar(nota)
        print(f"--- nota {vuelta + 1}: faltó {faltando or 'nada'}\n{nota}\n")
        if not faltando or vuelta == 3:
            break
        correcciones += 1
        pedido = respuesta_de_la_persona(faltando)

    total = Medida(
        f"ronda {args.ronda}",
        sum(m.llamadas_al_modelo for m in medidas),
        sum(m.tokens_entrada for m in medidas),
        sum(m.tokens_salida for m in medidas),
        sum(m.segundos for m in medidas),
    )
    grabaciones = sum(
        1 for m in agente.messages for b in m["content"] if "toolUse" in b and b["toolUse"]["name"] == "memoria_escribir"
    )
    TRANSCRIPCIONES.mkdir(parents=True, exist_ok=True)
    (TRANSCRIPCIONES / f"ronda-{args.ronda}.json").write_text(
        json.dumps(agente.messages, ensure_ascii=False, indent=1, default=str), encoding="utf-8"
    )
    print(total.linea())
    print(f"correcciones de la persona: {correcciones}  |  reglas cumplidas al final: {3 - len(faltando)}/3  |  guardados en la memoria: {grabaciones}")
    print("memoria ahora:")
    mostrar_memoria()


if __name__ == "__main__":
    main()
