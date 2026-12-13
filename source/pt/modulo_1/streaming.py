"""Módulo 1: streaming dos eventos do laço do agente, conversando no terminal.

`stream_async` devolve cada evento enquanto o agente trabalha: pedaços de texto,
mensagens que entram na conversa (inclusive pedidos de ferramenta) e o resultado
final. É o que uma interface usa para mostrar a resposta aparecendo.

Rode da pasta source/pt:
    python -m modulo_1.streaming

Perguntas para testar:
    Qual produto mais faturou em abril?
    E no Sul, no semestre inteiro?
    Compare março e junho por região.
"""

import asyncio

from strands import Agent

from comum.modelos import criar_modelo, nome_do_modelo
from modulo_1.vendas_csv import vendas_resumir


async def responder(agente: Agent, pergunta: str) -> None:
    """Imprime cada evento do laço enquanto ele acontece."""
    async for evento in agente.stream_async(pergunta):
        if "data" in evento:
            # Um pedaço do texto que o modelo está gerando.
            print(evento["data"], end="", flush=True)
        elif "message" in evento and evento["message"]["role"] == "assistant":
            # Uma mensagem completa do modelo: mostramos os pedidos de ferramenta.
            for bloco in evento["message"]["content"]:
                if "toolUse" in bloco:
                    pedido = bloco["toolUse"]
                    print(f"\n  [ferramenta] {pedido['name']}({pedido['input']})")
        elif "result" in evento:
            # O AgentResult final. invocation_context.usage conta só esta pergunta.
            uso = evento["result"].invocation_context.usage
            print(
                f"\n  [fim: {uso['turns_taken']} chamadas ao modelo, "
                f"{uso['inputTokens']} tokens de entrada, {uso['outputTokens']} de saída]\n"
            )


async def main() -> None:
    agente = Agent(
        model=criar_modelo(),
        system_prompt="Você analisa vendas. Use a ferramenta antes de responder; nunca invente números.",
        tools=[vendas_resumir],
        callback_handler=None,  # desliga a impressão automática: quem imprime é responder()
    )
    print(f"Modelo: {nome_do_modelo()}")
    print("Pergunte sobre as vendas de janeiro a junho de 2026. Digite 'sair' para terminar.\n")
    while True:
        try:
            pergunta = input("você> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if pergunta.lower() in {"sair", "exit", "quit"}:
            break
        if pergunta:
            await responder(agente, pergunta)


if __name__ == "__main__":
    asyncio.run(main())
