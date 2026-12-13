"""Módulo 3: uma tarefa longa em segundo plano, com Background Tasks.

O relatório de entregas demora 20 segundos. Em primeiro plano, o laço do agente para e espera.
Em segundo plano, a chamada devolve na hora um aviso de tarefa iniciada, o modelo segue com as
outras perguntas, e o resultado chega sozinho quando fica pronto: o Strands o entrega como se o
modelo tivesse chamado manage_background_task para buscá-lo.

Os segundos entre colchetes mostram quando cada passo aconteceu.

Rode da pasta source/pt:
    python -m modulo_3.segundo_plano
"""

from strands import Agent

from comum.metricas import Cronometro, medir, tabela
from comum.modelos import criar_modelo
from comum.passos import MostrarPassos
from modulo_3.base_interna import pedidos_buscar, relatorio_entregas_gerar

PERGUNTA = (
    "Gere o relatório de entregas de novembro de 2026. "
    "Enquanto isso, me diga quantos pedidos estão em trânsito e o valor total deles."
)

# always: estas ferramentas sempre rodam em segundo plano.
# agentic: o modelo escolhe, por um parâmetro extra que o Strands põe na ferramenta.
# never: nunca. Aqui só o relatório vai para o segundo plano, e o modelo não escolhe nada.
SEGUNDO_PLANO = {"always": [relatorio_entregas_gerar], "agentic": []}


def rodar(rotulo: str, background_tasks) -> object:
    agente = Agent(
        model=criar_modelo(),
        tools=[pedidos_buscar, relatorio_entregas_gerar],
        background_tasks=background_tasks,
        callback_handler=MostrarPassos(mostrar_tempo=True),
    )
    print(f"\n=== {rotulo}")
    with Cronometro() as tempo:
        resultado = agente(PERGUNTA)
    print()
    return medir(rotulo, resultado, tempo.segundos)


def main() -> None:
    medidas = [rodar("primeiro plano", None), rodar("segundo plano", SEGUNDO_PLANO)]
    print()
    print(tabela(medidas))


if __name__ == "__main__":
    main()
