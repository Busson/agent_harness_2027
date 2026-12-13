"""Módulo 3, laboratório: o agente de atendimento da loja.

Junta tudo do módulo:
  - ferramentas próprias sobre a base interna (base_interna.py);
  - dois serviços externos por MCP, transportadora e fornecedor, por stdio;
  - chamada de ferramentas por código, para perguntas que pedem muitas consultas;
  - o relatório de entregas em segundo plano: a conversa segue enquanto ele roda, e o
    resultado chega na sua próxima pergunta.

Rode da pasta source/pt:
    python -m modulo_3.laboratorio

Perguntas para testar, nesta ordem:
    Gere o relatório de entregas de novembro de 2026.
    Quais pedidos da Carolina Freitas estão atrasados, e onde eles estão?
    O fornecedor tem estoque dos produtos desses pedidos?
    Quais clientes têm mais de um pedido atrasado?
"""

from strands import Agent
from strands.tools.mcp import MCPClient
from strands_harness.tools import make_programmatic_tool_caller

from comum.modelos import criar_modelo, nome_do_modelo
from comum.passos import MostrarPassos, pedir_resumo_do_raciocinio
from modulo_3.base_interna import FERRAMENTAS, relatorio_entregas_gerar
from modulo_3.servidores import SERVIDORES

SISTEMA = """Você é o assistente de atendimento de uma loja online e ajuda o time interno.

Os dados da loja (clientes e pedidos) estão nas ferramentas próprias. O rastreio das encomendas
e o estoque do fornecedor são serviços externos, nas ferramentas com prefixo transportadora_ e
fornecedor_. Quando a pergunta pedir muitas consultas, prefira escrever um script com o
programmatic_tool_caller e imprimir só o resumo.

Uma boa resposta é curta, cita os números dos pedidos e diz de onde veio cada dado."""


def criar_agente() -> Agent:
    externos = MCPClient.load_servers(SERVIDORES, prefix_with_server_name=True)
    agente = Agent(
        model=criar_modelo(),
        system_prompt=SISTEMA,
        tools=[*FERRAMENTAS, *externos, make_programmatic_tool_caller()],
        # O relatório sempre vai para o segundo plano. wait_for_completion=False devolve a
        # resposta sem esperar por ele; o resultado entra na conversa na próxima pergunta.
        background_tasks={"always": [relatorio_entregas_gerar], "agentic": [], "wait_for_completion": False},
        callback_handler=MostrarPassos(),
    )
    pedir_resumo_do_raciocinio(agente)
    return agente


def conversar() -> None:
    agente = criar_agente()
    print(f"Modelo: {nome_do_modelo()}")
    print(f"Ferramentas: {', '.join(sorted(agente.tool_names))}")
    print("Pergunte o que quiser. Digite 'sair' para terminar.\n")
    while True:
        try:
            pergunta = input("você> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if pergunta.lower() in {"sair", "exit", "quit"}:
            break
        if pergunta:
            agente(pergunta)
            print("\n")


if __name__ == "__main__":
    conversar()
