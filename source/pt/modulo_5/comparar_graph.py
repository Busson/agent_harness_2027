"""Módulo 5, laboratório: o Swarm deste módulo contra o Graph do módulo 4, no mesmo incidente.

No Swarm, o modelo decide o caminho; no Graph, o seu código. Compara acerto, chamadas,
tokens e tempo. O Swarm aqui aprova a nota sozinho, para a comparação não depender de você.

Rode da pasta source/pt:
    python -m modulo_5.comparar_graph
    python -m modulo_5.comparar_graph --rodadas 3
"""

import argparse

from comum.metricas import tabela
from modulo_4 import grafo
from modulo_4.incidente import acerto
from modulo_5.equipe import criar_agentes, criar_swarm
from modulo_5.swarm_incidente import rodar


def swarm():
    agentes = criar_agentes()
    texto, medida, _ = rodar("swarm", agentes, criar_swarm(agentes), aprovar=True, estado={"aprovacao_automatica": True})
    return texto, medida


def main() -> None:
    argumentos = argparse.ArgumentParser()
    argumentos.add_argument("--rodadas", type=int, default=1)
    rodadas = argumentos.parse_args().rodadas

    medidas, acertos = [], []
    for rodada in range(1, rodadas + 1):
        for nome, resolver in [("swarm", swarm), ("graph", grafo.resolver)]:
            print(f"\n=== {nome}, rodada {rodada}")
            texto, medida = resolver()
            medida.rotulo = f"{nome} #{rodada}"
            medidas.append(medida)
            acertos.append(f"{medida.rotulo:<12} acerto {acerto(texto)}")
    print()
    print("\n".join(acertos))
    print()
    print(tabela(medidas))


if __name__ == "__main__":
    main()
