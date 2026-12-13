"""Módulo 4, padrão 3: Graph.

O caminho é declarado de antemão, como nós e arestas:

    triagem ──┬── analista_logs ─────┐
              ├── analista_metricas ─┼── diagnostico
              └── analista_mudancas ─┘

Os três analistas não dependem um do outro, então rodam em paralelo. Cada nó recebe a
tarefa original e a saída dos nós de que depende. Ninguém decide o caminho em tempo de
execução: ele é o mesmo em toda rodada, a não ser nas arestas condicionais (veja trio_app.py).

Rode da pasta source/pt:
    python -m modulo_4.grafo
"""

from strands import Agent
from strands.multiagent import GraphBuilder

from comum.metricas import Cronometro, chamadas_ao_modelo, medir
from comum.modelos import criar_modelo
from modulo_4.incidente import ESPECIALISTAS, TAREFA, acerto, alerta_ler, runbook_ler


def criar_grafo():
    triagem = Agent(
        name="triagem",
        model=criar_modelo(),
        system_prompt="Você faz a triagem de incidentes. Leia o alerta e o runbook e resuma sintoma, "
        "horário de início e severidade em até 6 linhas.",
        tools=[alerta_ler, runbook_ler],
        callback_handler=None,
    )
    analistas = [
        Agent(name=nome, model=criar_modelo(), system_prompt=prompt, tools=ferramentas, callback_handler=None)
        for nome, (prompt, ferramentas) in ESPECIALISTAS.items()
    ]
    diagnostico = Agent(
        name="diagnostico",
        model=criar_modelo(),
        system_prompt="Você fecha diagnósticos de incidentes. Com a triagem e os achados dos analistas, "
        "responda: severidade, causa raiz com evidências e a primeira ação recomendada. Seja breve.",
        callback_handler=None,
    )

    construtor = GraphBuilder()
    construtor.add_node(triagem, "triagem")
    for analista in analistas:
        construtor.add_node(analista, analista.name)
        construtor.add_edge("triagem", analista.name)
    construtor.add_node(diagnostico, "diagnostico")
    for analista in analistas:
        construtor.add_edge(analista.name, "diagnostico")
    construtor.set_entry_point("triagem")
    # Limites: um grafo sem laço não precisa deles, mas é bom costume.
    construtor.set_execution_timeout(300)
    construtor.set_max_node_executions(10)
    return construtor.build(), [triagem, *analistas, diagnostico]


def resolver():
    """Roda o padrão e devolve (texto da resposta, medida)."""
    grafo, agentes = criar_grafo()
    with Cronometro() as tempo:
        resultado = grafo(TAREFA)
    ordem = " → ".join(no.node_id for no in resultado.execution_order)
    print(f"ordem de execução: {ordem}")
    texto = str(resultado.results["diagnostico"].result)
    return texto, medir("graph", resultado, tempo.segundos, chamadas=chamadas_ao_modelo(agentes))


if __name__ == "__main__":
    texto, medida = resolver()
    print(f"\n{texto}\n")
    print(f"acerto: {acerto(texto)}")
    print(medida.linha())
