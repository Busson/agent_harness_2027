"""Módulo 4, padrão 4: Swarm, só a visão geral (o módulo 5 é todo dele).

No Swarm não há coordenador nem arestas. Cada especialista recebe uma ferramenta para passar
o trabalho a outro (handoff_to_agent), e o caminho emerge da tarefa: quem está com a vez decide
para quem passar, até alguém responder sem passar adiante. Os limites (max_handoffs, timeouts)
são o que impede o trabalho de ficar pulando de um para outro.

Rode da pasta source/pt:
    python -m modulo_4.swarm_visao
"""

from strands import Agent
from strands.multiagent import Swarm

from comum.metricas import Cronometro, chamadas_ao_modelo, medir
from comum.modelos import criar_modelo
from modulo_4.incidente import ESPECIALISTAS, TAREFA, acerto, alerta_ler, runbook_ler


def main() -> None:
    triagem = Agent(
        name="triagem",
        model=criar_modelo(),
        system_prompt="Você faz a triagem de incidentes com o alerta e o runbook, e passa a investigação "
        "aos analistas. Quem tiver a causa raiz com evidências fecha a resposta: severidade, causa e primeira ação.",
        tools=[alerta_ler, runbook_ler],
        callback_handler=None,
    )
    analistas = [
        Agent(name=nome, model=criar_modelo(), system_prompt=prompt, tools=ferramentas, callback_handler=None)
        for nome, (prompt, ferramentas) in ESPECIALISTAS.items()
    ]
    enxame = Swarm([triagem, *analistas], entry_point=triagem, max_handoffs=8, execution_timeout=300)

    with Cronometro() as tempo:
        resultado = enxame(TAREFA)
    print("caminho:", " → ".join(no.node_id for no in resultado.node_history))
    ultimo = resultado.node_history[-1].node_id
    texto = str(resultado.results[ultimo].result)
    print(f"\n{texto}\n\nacerto: {acerto(texto)}")
    print(medir("swarm", resultado, tempo.segundos, chamadas=chamadas_ao_modelo([triagem, *analistas])).linha())


if __name__ == "__main__":
    main()
