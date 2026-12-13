"""Módulo 3: executores de ferramentas, concorrente ou sequencial.

Quando o modelo pede várias ferramentas na mesma resposta, o executor decide como rodá-las.
O padrão do Agent é o ConcurrentToolExecutor, que roda todas ao mesmo tempo. O
SequentialToolExecutor roda uma de cada vez, na ordem pedida: use quando uma ferramenta
depende do efeito da anterior, ou quando o sistema do outro lado não aguenta paralelismo.

Cada cotação abaixo demora 2 segundos. O script faz a mesma pergunta com os dois executores.

Rode da pasta source/pt:
    python -m modulo_3.executores
"""

import asyncio
from typing import Literal

from strands import Agent, tool
from strands.tools.executors import ConcurrentToolExecutor, SequentialToolExecutor

from comum.metricas import Cronometro, medir, tabela
from comum.modelos import criar_modelo
from comum.passos import MostrarPassos

PRECOS = {"Rápida": 42.9, "Econômica": 27.5, "Expressa": 68.0}
PERGUNTA = "Cote o frete de uma caixa de 3 kg para a Bahia nas três transportadoras e diga qual é a mais barata."


@tool
async def frete_cotar(transportadora: Literal["Rápida", "Econômica", "Expressa"], uf_destino: str, peso_kg: float) -> dict:
    """Cota o frete numa transportadora parceira. Cada cotação consulta o sistema dela e demora.

    Args:
        transportadora: Transportadora a consultar.
        uf_destino: Sigla do estado de destino, como "BA".
        peso_kg: Peso da encomenda em quilos.
    """
    await asyncio.sleep(2)
    return {"transportadora": transportadora, "preco": round(PRECOS[transportadora] + 3.1 * peso_kg, 2)}


def main() -> None:
    medidas = []
    for rotulo, executor in [("concorrente", ConcurrentToolExecutor()), ("sequencial", SequentialToolExecutor())]:
        agente = Agent(
            model=criar_modelo(), tools=[frete_cotar], tool_executor=executor, callback_handler=MostrarPassos()
        )
        print(f"\n=== {rotulo}")
        with Cronometro() as tempo:
            resultado = agente(PERGUNTA)
        print()
        medidas.append(medir(rotulo, resultado, tempo.segundos))
    print()
    print(tabela(medidas))


if __name__ == "__main__":
    main()
