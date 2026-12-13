"""Module 4, lab: the same incident with agents as tools and with Graph.

Compares accuracy, model calls, tokens, and time. With --rounds N, repeats each pattern N
times: a single run does not say much, because time and tokens vary from one execution to another.

Run from the source/en folder:
    python -m module_4.compare_incident
    python -m module_4.compare_incident --rounds 3
"""

import argparse

from common.metrics import table
from module_4 import agents_as_tools, network_graph
from module_4.incident import accuracy

PATTERNS = {"agents as tools": agents_as_tools.resolve, "graph": network_graph.resolve}


def main() -> None:
    arguments = argparse.ArgumentParser()
    arguments.add_argument("--rounds", type=int, default=1)
    rounds = arguments.parse_args().rounds

    measures, accuracies = [], []
    for round_number in range(1, rounds + 1):
        for name, resolve in PATTERNS.items():
            print(f"\n=== {name}, round {round_number}")
            text, measurement = resolve()
            measurement.label = f"{name} #{round_number}"
            measures.append(measurement)
            accuracies.append(f"{measurement.label:<28} accuracy {accuracy(text)}")
    print()
    print("\n".join(accuracies))
    print()
    print(table(measures))


if __name__ == "__main__":
    main()
