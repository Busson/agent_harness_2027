"""Módulo 3: conectar un servidor MCP al agente, mediante stdio o HTTP.

MCPClient es un "proveedor de herramientas": entra en la lista tools de Agent como cualquier
herramienta, y el agente abre la conexión, lista las herramientas del servidor y la cierra al final.

Ejecuta desde la carpeta source/es:
    python -m modulo_3.mcp_conectar            # stdio: el agente inicia el servidor
    python -m modulo_3.mcp_conectar http       # HTTP: inicia el servidor antes, en otra terminal,
                                               # con python -m modulo_3.servidor_transportista --http
"""

import sys

from mcp import StdioServerParameters, stdio_client
from strands import Agent
from strands.tools.mcp import MCPClient

from comun.modelos import crear_modelo
from comun.pasos import MostrarPasos
from modulo_3.servidores import SOURCE

PREGUNTA = "¿Cómo está el pedido BR309508501LJ? ¿Y cuánto tarda una entrega a Bahia, con 2 kg?"


def cliente_stdio() -> MCPClient:
    # stdio: el cliente inicia el servidor como un proceso hijo y se comunica mediante la entrada y la salida estándar.
    # Es adecuado para servidores locales: no necesita un puerto y el servidor muere junto con el agente.
    parametros = StdioServerParameters(
        command=sys.executable, args=["-m", "modulo_3.servidor_transportista"], cwd=SOURCE
    )
    return MCPClient(lambda: stdio_client(parametros))


def cliente_http() -> MCPClient:
    # Streamable HTTP: el servidor ya está en ejecución, de forma local o remota, y atiende a varios clientes.
    # Es el transporte de los servidores en la nube; headers= lleva un token, auth= usa OAuth.
    return MCPClient(url="http://127.0.0.1:8765/mcp")


def main() -> None:
    transporte = sys.argv[1] if len(sys.argv) > 1 else "stdio"
    cliente = cliente_http() if transporte == "http" else cliente_stdio()
    agente = Agent(
        model=crear_modelo(),
        tools=[cliente],
        system_prompt="Atiendes a clientes de una tienda en línea. Responde en español, en pocas líneas.",
        callback_handler=MostrarPasos(),
    )
    print(f"Transporte: {transporte} | herramientas del servidor: {', '.join(agente.tool_names)}\n")
    print(f"tú> {PREGUNTA}")
    agente(PREGUNTA)
    print()


if __name__ == "__main__":
    main()
