"""Módulo 4, padrão 1: agentes como ferramentas.

Um coordenador recebe a tarefa e decide quais especialistas chamar, em que ordem e quantas
vezes. Cada especialista é um Agent completo, com prompt e ferramentas próprias, embrulhado
por as_tool(): para o coordenador, ele é só mais uma ferramenta.

O caminho não está escrito em lugar nenhum: o modelo do coordenador o escolhe.

Rode da pasta source/pt:
    python -m modulo_4.agentes_como_ferramentas
"""

from strands import Agent

from comum.metricas import Cronometro, medir
from comum.modelos import criar_modelo
from comum.passos import MostrarPassos
from modulo_4.incidente import ESPECIALISTAS, TAREFA, acerto, alerta_ler, runbook_ler

COORDENADOR = """Você coordena a resposta a incidentes de uma loja online.
Leia o alerta e o runbook, consulte os especialistas de que precisar e feche com:
severidade, causa raiz com evidências e a primeira ação recomendada. Seja breve."""


def criar_especialista(nome: str) -> Agent:
    prompt, ferramentas = ESPECIALISTAS[nome]
    return Agent(
        name=nome,
        # A descrição é o que o coordenador lê para decidir quando chamar este especialista.
        description=prompt.split(".")[0] + ".",
        model=criar_modelo(),
        system_prompt=prompt,
        tools=ferramentas,
        callback_handler=None,
    )


def criar_coordenador() -> Agent:
    especialistas = [criar_especialista(nome).as_tool() for nome in ESPECIALISTAS]
    return Agent(
        model=criar_modelo(),
        system_prompt=COORDENADOR,
        tools=[alerta_ler, runbook_ler, *especialistas],
        callback_handler=MostrarPassos(mostrar_tempo=True),
    )


def resolver():
    """Roda o padrão e devolve (texto da resposta, medida)."""
    coordenador = criar_coordenador()
    with Cronometro() as tempo:
        resultado = coordenador(TAREFA)
    return str(resultado), medir("agentes como ferramentas", resultado, tempo.segundos)


if __name__ == "__main__":
    texto, medida = resolver()
    print(f"\n\nacerto: {acerto(texto)}")
    print(medida.linha())
