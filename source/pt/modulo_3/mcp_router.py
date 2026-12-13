"""Módulo 3: o MCP router, para quando há muitos servidores.

Ligar cada servidor direto põe todas as ferramentas de todos eles no contexto, em toda chamada.
Com o router, o agente vê uma ferramenta só, mcp_router, e a lista de servidores permitidos.
Ele conecta ao servidor que precisa, lista as ferramentas dele e chama a que quer, sob demanda.

O script faz a mesma pergunta das duas formas e compara chamadas, tokens e tempo.

Rode da pasta source/pt:
    python -m modulo_3.mcp_router
"""

from strands import Agent
from strands.tools.mcp import MCPClient
from strands.vended_tools.mcp_router import make_mcp_router

from comum.metricas import Cronometro, medir, tabela
from comum.modelos import criar_modelo
from comum.passos import MostrarPassos
from modulo_3.servidores import SERVIDORES

PERGUNTA = (
    "O pedido com rastreio BR669251555LJ está atrasado? "
    "E o fornecedor tem o Monitor Lince 27 em estoque? Se não, em quantos dias repõe?"
)
SISTEMA = "Você atende clientes de uma loja online. Responda em português, em poucas linhas."


def rodar(rotulo: str, ferramentas: list):
    agente = Agent(model=criar_modelo(), tools=ferramentas, system_prompt=SISTEMA, callback_handler=MostrarPassos())
    print(f"\n=== {rotulo} | ferramentas no contexto: {', '.join(agente.tool_names)}")
    with Cronometro() as tempo:
        resultado = agente(PERGUNTA)
    print()
    return medir(rotulo, resultado, tempo.segundos)


def main() -> None:
    # Direto: um MCPClient por servidor; as ferramentas de todos entram no contexto.
    # prefix_with_server_name evita colisão quando dois servidores têm ferramentas com o mesmo nome.
    diretos = MCPClient.load_servers(SERVIDORES, prefix_with_server_name=True)

    # Router: uma ferramenta, presa a uma lista de servidores permitidos.
    router = make_mcp_router(servers=SERVIDORES)

    medidas = [rodar("direto", diretos), rodar("router", [router])]
    print()
    print(tabela(medidas))


if __name__ == "__main__":
    main()
