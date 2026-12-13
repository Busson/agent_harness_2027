"""Módulo 4, padrão 5: A2A, o lado do cliente.

O coordenador de agentes_como_ferramentas.py, com uma troca: o analista de mudanças agora é
remoto, o do a2a_servidor.py. O A2AAgent lê o cartão do agente remoto e conversa com ele
pelo protocolo; aqui ele vira uma ferramenta do coordenador.

Rode da pasta source/pt, com o servidor no ar em outro terminal:
    python -m modulo_4.a2a_cliente
"""

import asyncio

from strands import Agent, tool
from strands.agent import A2AAgent

from comum.metricas import Cronometro, medir
from comum.modelos import criar_modelo
from comum.passos import MostrarPassos
from modulo_4.agentes_como_ferramentas import COORDENADOR, criar_especialista
from modulo_4.incidente import TAREFA, acerto, alerta_ler, runbook_ler

remoto = A2AAgent(endpoint="http://127.0.0.1:9000")


@tool
async def analista_mudancas(pergunta: str) -> str:
    """Pergunta ao analista de mudanças, um agente de outro time, por A2A. Ele conhece os deploys e as
    mudanças de configuração recentes e diz quais coincidem com o sintoma.

    Args:
        pergunta: O que investigar, com o horário de início do sintoma.
    """
    resultado = await remoto.invoke_async(pergunta)
    return str(resultado)


def main() -> None:
    cartao = asyncio.run(remoto.get_agent_card())  # o cartão diz quem é o agente remoto e o que ele faz
    print(f"Agente remoto: {cartao.name}: {cartao.description}\n")
    coordenador = Agent(
        model=criar_modelo(),
        system_prompt=COORDENADOR,
        tools=[
            alerta_ler,
            runbook_ler,
            criar_especialista("analista_logs").as_tool(),
            criar_especialista("analista_metricas").as_tool(),
            analista_mudancas,
        ],
        callback_handler=MostrarPassos(mostrar_tempo=True),
    )
    with Cronometro() as tempo:
        resultado = coordenador(TAREFA)
    print(f"\n\nacerto: {acerto(str(resultado))}")
    # Os tokens do agente remoto não entram na conta: ele roda no servidor, que é de outro time.
    print(medir("coordenador + A2A", resultado, tempo.segundos).linha())


if __name__ == "__main__":
    main()
