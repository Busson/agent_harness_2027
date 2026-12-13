"""Módulo 4, padrão 2: workflow no próprio código.

Quando os passos são conhecidos e a ordem é fixa, não precisa de framework multiagente:
é Python chamando agentes, um depois do outro, e passando o texto adiante. É o padrão mais
barato e mais fácil de depurar. O preço é a rigidez: um caso que pede outro caminho não cabe.

Rode da pasta source/pt:
    python -m modulo_4.workflow
"""

from strands import Agent

from comum.metricas import Cronometro, Medida
from comum.modelos import criar_modelo
from modulo_4.incidente import ESPECIALISTAS, TAREFA, acerto, alerta_ler, runbook_ler


def agente(prompt: str, ferramentas: list) -> Agent:
    return Agent(model=criar_modelo(), system_prompt=prompt, tools=ferramentas, callback_handler=None)


def main() -> None:
    usados = []
    with Cronometro() as tempo:
        # Passo 1: triagem, com o alerta e o runbook.
        triagem = agente("Você faz a triagem de incidentes. Seja breve.", [alerta_ler, runbook_ler])
        usados.append(triagem)
        resumo = str(triagem(f"{TAREFA}\nPor enquanto, só resuma o sintoma, o horário de início e a severidade."))
        print(f"[triagem]\n{resumo}\n")

        # Passo 2: cada especialista, em sequência, com o resumo da triagem.
        achados = []
        for nome, (prompt, ferramentas) in ESPECIALISTAS.items():
            especialista = agente(prompt, ferramentas)
            usados.append(especialista)
            achado = str(especialista(f"Incidente:\n{resumo}"))
            achados.append(f"{nome}:\n{achado}")
            print(f"[{nome}]\n{achado}\n")

        # Passo 3: diagnóstico, juntando tudo.
        diagnostico = agente("Você fecha diagnósticos de incidentes. Seja breve.", [])
        usados.append(diagnostico)
        final = str(diagnostico(f"{TAREFA}\n\nTriagem:\n{resumo}\n\nAchados:\n" + "\n\n".join(achados)))
    print(f"[diagnóstico]\n{final}\n")
    print(f"acerto: {acerto(final)}")
    entrada = sum(a.event_loop_metrics.accumulated_usage["inputTokens"] for a in usados)
    saida = sum(a.event_loop_metrics.accumulated_usage["outputTokens"] for a in usados)
    chamadas = sum(a.event_loop_metrics.cycle_count for a in usados)
    print(Medida("workflow", chamadas, entrada, saida, tempo.segundos).linha())


if __name__ == "__main__":
    main()
