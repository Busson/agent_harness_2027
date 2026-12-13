"""Módulo 6: un resultado de herramienta demasiado grande y tres formas de manejarlo.

La herramienta logs_exportar devuelve las líneas crudas de un servicio: 387 líneas de pagos,
cerca de 66 mil caracteres. Sin gestión, todo este texto entra en la conversación y se reenvía al
modelo en cada llamada posterior. Las otras dos versiones sacan el texto de la conversación:

- context_manager: ContextManager con el preset large_tool_offloading reemplaza el resultado por un
  fragmento de 1.000 tokens y guarda el original en un archivo; la herramienta retrieve_context lo busca allí.
- offloader: el plugin ContextOffloader hace lo mismo cuando termina la herramienta y guarda
  el original en archivos de salida/artefactos/.

Ejecuta desde la carpeta source/es:
    python -m modulo_6.contexto
"""

import json
import re

from strands import tool
from strands.context_manager import ContextManager
from strands.vended_plugins.context_offloader import ContextOffloader, FileStorage

from comun.metricas import Cronometro, medir, tabla
from modulo_4.incidente import LOGS, SERVICIOS
from modulo_6.asistente import SALIDA, crear_asistente


@tool
def logs_exportar(servicio: SERVICIOS) -> str:
    """Exporta todas las líneas de log de un servicio en 2026-12-09, de las 13:00 a las 14:45, una por línea.

    Args:
        servicio: El servicio cuyos logs se exportarán.
    """
    lineas = [linea for linea in LOGS if linea["servicio"] == servicio]
    return "\n".join(f"{l['ts']} {l['nivel']} {l['mensaje']}" for l in lineas)


PREGUNTA = (
    "Exporta los logs de pagos y responde: ¿cuántas líneas de PoolTimeout hubo, a qué hora "
    "(con segundos) apareció la primera y a qué hora apareció la última?"
)

_POOL = [l for l in LOGS if l["servicio"] == "pagos" and "PoolTimeout" in l["mensaje"]]
ESPERADO = {"total": str(len(_POOL)), "primera": _POOL[0]["ts"][11:19], "ultima": _POOL[-1]["ts"][11:19]}


def verificar(texto: str) -> str:
    hallazgos = [nombre for nombre, valor in ESPERADO.items() if re.search(rf"(?<!\d){re.escape(valor)}(?!\d)", texto)]
    return f"{len(hallazgos)}/3 ({', '.join(hallazgos) or 'nada'})"


def versiones():
    yield "sin gestión", {}
    yield "context_manager", {
        "context_manager": ContextManager(strategies=["large_tool_offloading"], archive=True),
    }
    yield "offloader", {
        "plugins": [ContextOffloader(storage=FileStorage(str(SALIDA / "artefactos")))],
    }


def main() -> None:
    print(f"Esperado: {json.dumps(ESPERADO)}\n")
    medidas, aciertos = [], []
    for rotulo, extras in versiones():
        agente = crear_asistente(herramientas=[logs_exportar], **extras)
        with Cronometro() as c:
            resultado = agente(PREGUNTA)
        herramientas = [
            bloque["toolUse"]["name"]
            for mensaje in agente.messages
            for bloque in mensaje["content"]
            if "toolUse" in bloque
        ]
        medidas.append(medir(rotulo, resultado, c.segundos))
        aciertos.append(f"{rotulo:<16} acierto {verificar(str(resultado))}  herramientas: {', '.join(herramientas)}")
        print(f"--- {rotulo}\n{str(resultado).strip()}\n")
    print(tabla(medidas))
    print("\n".join(aciertos))


if __name__ == "__main__":
    main()
