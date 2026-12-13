"""Módulo 5, laboratorio: el Swarm de este módulo contra el Graph del módulo 4, en el mismo incidente.

En el Swarm, el modelo decide el camino; en el Graph, tu código. Compara aciertos, llamadas,
tokens y tiempo. El Swarm aquí aprueba la nota por sí solo, para que la comparación no dependa de ti.

Ejecuta desde la carpeta source/es:
    python -m modulo_5.comparar_graph
    python -m modulo_5.comparar_graph --rondas 3
"""

import argparse

from comun.metricas import tabla
from modulo_4 import grafo
from modulo_4.incidente import acierto
from modulo_5.equipo import crear_agentes, crear_swarm
from modulo_5.swarm_incidente import ejecutar


def swarm():
    agentes = crear_agentes()
    texto, medida, _ = ejecutar("swarm", agentes, crear_swarm(agentes), aprobar=True, estado={"aprobacion_automatica": True})
    return texto, medida


def main() -> None:
    argumentos = argparse.ArgumentParser()
    argumentos.add_argument("--rondas", type=int, default=1)
    rondas = argumentos.parse_args().rondas

    medidas, aciertos = [], []
    for ronda in range(1, rondas + 1):
        for nombre, resolver in [("swarm", swarm), ("graph", grafo.resolver)]:
            print(f"\n=== {nombre}, ronda {ronda}")
            texto, medida = resolver()
            medida.rotulo = f"{nombre} #{ronda}"
            medidas.append(medida)
            aciertos.append(f"{medida.rotulo:<12} acierto {acierto(texto)}")
    print()
    print("\n".join(aciertos))
    print()
    print(tabla(medidas))


if __name__ == "__main__":
    main()
