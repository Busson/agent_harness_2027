"""Módulo 2: qué monta create_harness() y cómo sobrescribir cada valor predeterminado.

Monta el harness de varias maneras y muestra, para cada una, las herramientas, el tamaño
del prompt de sistema y la memoria. No se realiza ninguna llamada al modelo.

La búsqueda web nativa del proveedor (web_search) se ejecuta en el servidor del modelo y no
aparece en tool_names; web_fetch sí.

Ejecuta desde la carpeta source/es:
    python -m modulo_2.rayo_x
"""

from strands import Agent
from strands.vended_plugins.todos import Todos
from strands_harness import create_harness

from comun.modelos import nombre_del_modelo

MODELO = nombre_del_modelo()

VARIANTES: dict[str, dict] = {
    # Todo con los valores predeterminados.
    "predeterminado": {},
    # Un mapa EDITA el conjunto predeterminado de herramientas: False quita, True agrega.
    "sin web y sin subagente": {
        "builtin_tools": {"web_fetch": False, "web_search": False, "subagent": False},
    },
    # Una lista FIJA exactamente las herramientas indicadas.
    "solo lectura de archivos": {"builtin_tools": ["read"]},
    # La lista de tareas es opcional: viene del SDK como plugin.
    "con lista de tareas": {"plugins": [Todos()]},
    # instructions se agrega después del contrato del harness, al final del prompt de sistema.
    "con instrucciones del dominio": {
        "instructions": "Revisas código Python de una tienda virtual. Responde en español.",
    },
    # La memoria a largo plazo y las sesiones guardadas en disco vienen activadas; se pueden desactivar.
    "sin memoria y sin sesión": {"memory": False, "session": False},
    # Cualquier argumento de Agent se pasa directamente y prevalece sobre el atajo del harness.
    "prompt de sistema propio": {"system_prompt": "Eres un asistente. Responde en una frase."},
}


def describir(nombre: str, opciones: dict) -> None:
    agente = create_harness(model=MODELO, **opciones)
    assert isinstance(agente, Agent)  # el harness devuelve un Agent común del SDK
    memoria = "activada" if agente.memory_manager is not None else "desactivada"
    print(f"\n{nombre}")
    print(f"  herramientas: {', '.join(sorted(agente.tool_names))}")
    print(f"  prompt de sistema: {len(agente.system_prompt or '')} caracteres")
    print(f"  memoria a largo plazo: {memoria}")


if __name__ == "__main__":
    print(f"Modelo: {MODELO}")
    for nombre, opciones in VARIANTES.items():
        describir(nombre, opciones)
