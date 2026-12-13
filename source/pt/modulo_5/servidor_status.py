"""Módulo 5, exercício de Interoperable Context: a ferramenta do especialista de comunicação como servidor MCP.

É a mesma função status.publicar que o Swarm usa. Por MCP, qualquer agente a usa: um harness do
Strands, o Claude Code, um agente de outro fornecedor.

Rode da pasta source/pt; o agente que usa o servidor o inicia por stdio sozinho:
    python -m modulo_5.servidor_status
"""

from mcp.server.mcpserver import MCPServer

from modulo_5 import status

servidor = MCPServer(name="status", instructions="Página de status da loja online.")


@servidor.tool()
def status_publicar(incidente: str, texto: str) -> str:
    """Publica uma nota na página de status do incidente, que os clientes leem.

    Args:
        incidente: Identificador do incidente, como "INC-4127".
        texto: A nota, como os clientes vão ler.
    """
    return status.publicar(incidente, texto)


if __name__ == "__main__":
    servidor.run()
