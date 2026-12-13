"""Módulo 3, laboratorio: el agente de atención de la tienda.

Reúne todo lo del módulo:
  - herramientas propias sobre la base interna (base_interna.py);
  - dos servicios externos por MCP, transportadora y proveedor, mediante stdio;
  - llamada a herramientas por código, para preguntas que requieren muchas consultas;
  - el informe de entregas en segundo plano: la conversación continúa mientras se ejecuta, y el
    resultado llega en tu próxima pregunta.

Ejecútalo desde la carpeta source/es:
    python -m modulo_3.laboratorio

Preguntas para probar, en este orden:
    Genera el informe de entregas de noviembre de 2026.
    ¿Qué pedidos de Carolina Freitas están atrasados y dónde están?
    ¿El proveedor tiene existencias de los productos de esos pedidos?
    ¿Qué clientes tienen más de un pedido atrasado?
"""

from strands import Agent
from strands.tools.mcp import MCPClient
from strands_harness.tools import make_programmatic_tool_caller

from comun.modelos import crear_modelo, nombre_del_modelo
from comun.pasos import MostrarPasos, pedir_resumen_del_razonamiento
from modulo_3.base_interna import HERRAMIENTAS, generar_informe_entregas
from modulo_3.servidores import SERVIDORES

SISTEMA = """Eres el asistente de atención de una tienda en línea y ayudas al equipo interno.

Los datos de la tienda (clientes y pedidos) están en las herramientas propias. El rastreo de los envíos
y el inventario del proveedor son servicios externos, en las herramientas con prefijo transportadora_ y
proveedor_. Cuando la pregunta requiera muchas consultas, prefiere escribir un script con el
programmatic_tool_caller e imprimir solo el resumen.

Una buena respuesta es breve, cita los números de los pedidos y dice de dónde provino cada dato."""


def crear_agente() -> Agent:
    externos = MCPClient.load_servers(SERVIDORES, prefix_with_server_name=True)
    agente = Agent(
        model=crear_modelo(),
        system_prompt=SISTEMA,
        tools=[*HERRAMIENTAS, *externos, make_programmatic_tool_caller()],
        # El informe siempre se ejecuta en segundo plan. wait_for_completion=False devuelve la
        # respuesta sin esperar por él; el resultado se incorpora a la conversación en la próxima pregunta.
        background_tasks={"always": [generar_informe_entregas], "agentic": [], "wait_for_completion": False},
        callback_handler=MostrarPasos(),
    )
    pedir_resumen_del_razonamiento(agente)
    return agente


def conversar() -> None:
    agente = crear_agente()
    print(f"Modelo: {nombre_del_modelo()}")
    print(f"Herramientas: {', '.join(sorted(agente.tool_names))}")
    print("Pregunta lo que quieras. Escribe 'exit' para terminar.\n")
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


if __name__ == "__main__":
    conversar()
