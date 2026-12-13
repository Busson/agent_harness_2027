"""Módulo 5, ejercicio de Interoperable Context: la herramienta del especialista en comunicación como servidor MCP.

Es la misma función status.publicar que usa Swarm. A través de MCP, cualquier agente puede usarla: un harness de
Strands, Claude Code, un agente de otro proveedor.

Ejecuta desde la carpeta source/es; el agente que usa el servidor lo inicia por stdio por sí solo:
    python -m modulo_5.servidor_status
"""

from mcp.server.mcpserver import MCPServer

from modulo_5 import status

servidor = MCPServer(name="status", instructions="Página de estado de la tienda en línea.")


@servidor.tool()
def status_publicar(incidente: str, texto: str) -> str:
    """Publica una nota en la página de estado del incidente, que los clientes leen.

    Args:
        incidente: Identificador del incidente, como "INC-4127".
        texto: La nota, tal como la leerán los clientes.
    """
    return status.publicar(incidente, texto)


if __name__ == "__main__":
    servidor.run()
