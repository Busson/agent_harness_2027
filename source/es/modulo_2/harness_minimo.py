"""Módulo 2: un agente completo en una línea, con el Strands harness.

create_harness() devuelve un strands.Agent común, ya configurado con prompt de sistema,
shell, herramientas de archivos, acceso a la web, gestión de contexto y caché, memoria
de largo plazo, sesiones, subagente y Agent Skills.

El modelo se indica por nombre, en el formato "proveedor/nombre", el mismo STRANDS_MODEL del .env.

Atención: el shell y las herramientas de archivos actúan en tu máquina, en la carpeta desde la que
ejecutaste el script, sin aislamiento. El módulo 8 trata sobre cómo aislar la ejecución.

Ejecútalo desde la carpeta source/es:
    python -m modulo_2.harness_minimo

Preguntas para probar:
    ¿Qué hay en esta carpeta? Resúmelo en tres líneas.
    ¿Cuál es el archivo Python más grande de aquí y qué hace?
    Recuerda que prefiero respuestas en viñetas.
"""

from strands_harness import create_harness

from comun.modelos import nombre_del_modelo
from comun.pasos import MostrarPasos, pedir_resumen_del_razonamiento

# MostrarPasos imprime el razonamiento, cada llamada a una herramienta y la respuesta a medida que llegan.
agente = create_harness(model=nombre_del_modelo(), callback_handler=MostrarPasos())
pedir_resumen_del_razonamiento(agente)


def conversar() -> None:
    print(f"Modelo: {nombre_del_modelo()} | sesión: {agente.session_id}")
    print(f"Herramientas: {', '.join(sorted(agente.tool_names))}")
    print("Pregunta lo que quieras. Escribe 'exit' para terminar.\n")
    try:
        while True:
            try:
                pregunta = input("tú> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if pregunta.lower() in {"salir", "exit", "quit"}:
                break
            if pregunta:
                agente(pregunta)
                print("\n")
    finally:
        # La memoria de largo plazo se extrae en segundo plano; shutdown() guarda lo que falta.
        agente.shutdown()
        print(f"Para retomar esta conversación, pasa session={{'id': '{agente.session_id}'}} a create_harness.")


if __name__ == "__main__":
    conversar()
