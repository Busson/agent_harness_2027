"""Módulo 4, laboratório: o mesmo incidente com agentes como ferramentas e com Graph.

Compara acerto, chamadas ao modelo, tokens e tempo. Com --rodadas N, repete cada padrão N
vezes: uma rodada só não diz muito, porque tempo e tokens variam de uma execução para outra.

Rode da pasta source/pt:
    python -m modulo_4.comparar_incidente
    python -m modulo_4.comparar_incidente --rodadas 3
"""

import argparse

from comum.metricas import tabela
from modulo_4 import agentes_como_ferramentas, grafo
from modulo_4.incidente import acerto

PADROES = {"agentes como ferramentas": agentes_como_ferramentas.resolver, "graph": grafo.resolver}


def main() -> None:
    argumentos = argparse.ArgumentParser()
    argumentos.add_argument("--rodadas", type=int, default=1)
    rodadas = argumentos.parse_args().rodadas

    medidas, acertos = [], []
    for rodada in range(1, rodadas + 1):
        for nome, resolver in PADROES.items():
            print(f"\n=== {nome}, rodada {rodada}")
            texto, medida = resolver()
            medida.rotulo = f"{nome} #{rodada}"
            medidas.append(medida)
            acertos.append(f"{medida.rotulo:<28} acerto {acerto(texto)}")
    print()
    print("\n".join(acertos))
    print()
    print(tabela(medidas))


if __name__ == "__main__":
    main()
