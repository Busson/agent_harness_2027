"""Módulo 3: conectar um servidor MCP ao agente, por stdio ou por HTTP.

O MCPClient é um "provedor de ferramentas": entra na lista tools do Agent como qualquer
ferramenta, e o agente abre a conexão, lista as ferramentas do servidor e fecha no fim.

Rode da pasta source/pt:
    python -m modulo_3.mcp_conectar            # stdio: o agente inicia o servidor
    python -m modulo_3.mcp_conectar http       # HTTP: inicie o servidor antes, em outro terminal,
                                               # com python -m modulo_3.servidor_transportadora --http
"""

import sys

from mcp import StdioServerParameters, stdio_client
from strands import Agent
from strands.tools.mcp import MCPClient

from comum.modelos import criar_modelo
from comum.passos import MostrarPassos
from modulo_3.servidores import SOURCE

PERGUNTA = "Como está a encomenda BR309508501LJ? E quanto tempo leva uma entrega para a Bahia, com 2 kg?"


def cliente_stdio() -> MCPClient:
    # stdio: o cliente inicia o servidor como um processo filho e conversa pela entrada e saída padrão.
    # Bom para servidores locais: nada de porta, e o servidor morre junto com o agente.
    parametros = StdioServerParameters(
        command=sys.executable, args=["-m", "modulo_3.servidor_transportadora"], cwd=SOURCE
    )
    return MCPClient(lambda: stdio_client(parametros))


def cliente_http() -> MCPClient:
    # Streamable HTTP: o servidor já está rodando, local ou remoto, e atende vários clientes.
    # É o transporte de servidores na nuvem; headers= leva um token, auth= faz OAuth.
    return MCPClient(url="http://127.0.0.1:8765/mcp")


def main() -> None:
    transporte = sys.argv[1] if len(sys.argv) > 1 else "stdio"
    cliente = cliente_http() if transporte == "http" else cliente_stdio()
    agente = Agent(
        model=criar_modelo(),
        tools=[cliente],
        system_prompt="Você atende clientes de uma loja online. Responda em português, em poucas linhas.",
        callback_handler=MostrarPassos(),
    )
    print(f"Transporte: {transporte} | ferramentas do servidor: {', '.join(agente.tool_names)}\n")
    print(f"você> {PERGUNTA}")
    agente(PERGUNTA)
    print()


if __name__ == "__main__":
    main()
