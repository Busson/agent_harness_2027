"""Módulo 4, laboratorio: el mismo incidente con agentes como herramientas y con Graph.

Compara acierto, llamadas al modelo, tokens y tiempo. Con --rondas N, repite cada patrón N
veces: una sola ronda no dice mucho, porque el tiempo y los tokens varían de una ejecución a otra.

Ejecútalo desde la carpeta source/es:
    python -m modulo_4.comparar_incidente
    python -m modulo_4.comparar_incidente --rondas 3
"""

import argparse

from comun.metricas import tabla
from modulo_4 import agentes_como_herramientas, grafo
from modulo_4.incidente import acierto

PATRONES = {"agentes como herramientas": agentes_como_herramientas.resolver, "graph": grafo.resolver}


def main() -> None:
    argumentos = argparse.ArgumentParser()
    argumentos.add_argument("--rondas", type=int, default=1)
    rondas = argumentos.parse_args().rondas

    medidas, aciertos = [], []
    for ronda in range(1, rondas + 1):
        for nombre, resolver in PATRONES.items():
            print(f"\n=== {nombre}, ronda {ronda}")
            texto, medida = resolver()
            medida.rotulo = f"{nombre} #{ronda}"
            medidas.append(medida)
            aciertos.append(f"{medida.rotulo:<28} acierto {acierto(texto)}")
    print()
    print("\n".join(aciertos))
    print()
    print(tabla(medidas))


if __name__ == "__main__":
    main()
