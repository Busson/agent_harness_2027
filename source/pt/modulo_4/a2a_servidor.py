"""Módulo 4, padrão 5: A2A, o lado do servidor.

Imagine que o histórico de deploys é de outro time, que mantém o próprio agente. Com o
protocolo Agent-to-Agent, esse time publica o agente como um serviço HTTP, com um cartão
(agent card) que diz o nome, a descrição e as habilidades. Quem usa não vê o prompt, o
modelo nem as ferramentas: só manda mensagens e recebe respostas.

Rode da pasta source/pt, num terminal, e deixe aberto:
    python -m modulo_4.a2a_servidor
O cartão fica em http://127.0.0.1:9000/.well-known/agent-card.json
"""

import logging

from strands import Agent
from strands.multiagent.a2a import A2AServer

from comum.modelos import criar_modelo
from modulo_4.incidente import ESPECIALISTAS

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def criar_analista(_contexto: str | None = None) -> Agent:
    """Cria um analista novo para cada conversa (contexto) A2A."""
    prompt, ferramentas = ESPECIALISTAS["analista_mudancas"]
    return Agent(
        name="analista_mudancas",
        description="Analisa deploys e mudanças de configuração recentes da loja e diz quais coincidem com um sintoma.",
        model=criar_modelo(),
        system_prompt=prompt,
        tools=ferramentas,
        callback_handler=None,
    )


if __name__ == "__main__":
    # agent_factory cria um agente por contexto: conversas de clientes diferentes não se misturam.
    servidor = A2AServer(agent_factory=criar_analista, host="127.0.0.1", port=9000)
    servidor.serve()
