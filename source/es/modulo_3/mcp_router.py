"""Módulo 3: el router MCP, para cuando hay muchos servidores.

Conectar cada servidor directamente pone todas las herramientas de todos ellos en el contexto, en cada llamada.
Con el router, el agente ve una sola herramienta, mcp_router, y la lista de servidores permitidos.
Se conecta al servidor que necesita, lista sus herramientas y llama a la que quiere, según la demanda.

El script hace la misma pregunta de las dos formas y compara llamadas, tokens y tiempo.

Ejecútalo desde la carpeta source/es:
    python -m modulo_3.mcp_router
"""

from strands import Agent
from strands.tools.mcp import MCPClient
from strands.vended_tools.mcp_router import make_mcp_router

from comun.metricas import Cronometro, medir, tabla
from comun.modelos import crear_modelo
from comun.pasos import MostrarPasos
from modulo_3.servidores import SERVIDORES

PREGUNTA = (
    "¿El pedido con rastreo BR669251555LJ está atrasado? "
    "¿Y el proveedor tiene el Monitor Lince 27 en existencia? Si no, ¿en cuántos días se repone?"
)
SISTEMA = "Atiendes a clientes de una tienda en línea. Responde en español, en pocas líneas."


def ejecutar(rotulo: str, herramientas: list):
    agente = Agent(model=crear_modelo(), tools=herramientas, system_prompt=SISTEMA, callback_handler=MostrarPasos())
    print(f"\n=== {rotulo} | herramientas en el contexto: {', '.join(agente.tool_names)}")
    with Cronometro() as tiempo:
        resultado = agente(PREGUNTA)
    print()
    return medir(rotulo, resultado, tiempo.segundos)


def main() -> None:
    # Directo: un MCPClient por servidor; las herramientas de todos entran en el contexto.
    # prefix_with_server_name evita colisiones cuando dos servidores tienen herramientas con el mismo nombre.
    directos = MCPClient.load_servers(SERVIDORES, prefix_with_server_name=True)

    # Router: una herramienta, vinculada a una lista de servidores permitidos.
    router = make_mcp_router(servers=SERVIDORES)

    medidas = [ejecutar("directo", directos), ejecutar("router", [router])]
    print()
    print(tabla(medidas))


if __name__ == "__main__":
    main()
