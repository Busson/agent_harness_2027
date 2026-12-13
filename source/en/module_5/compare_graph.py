"""Module 5, lab: this module's Swarm versus module 4's Graph, on the same incident.

In Swarm, the model decides the path; in Graph, your code does. Compare accuracy, calls,
tokens, and time. The Swarm here approves the note on its own, so the comparison does not depend on you.

Run from the source/en folder:
    python -m module_5.compare_graph
    python -m module_5.compare_graph --rounds 3
"""

import argparse

from common.metrics import table
from module_4 import network_graph
from module_4.incident import accuracy
from module_5.team import create_agents, create_swarm
from module_5.swarm_incident import run


def swarm():
    agents = create_agents()
    text, measurement, _ = run("swarm", agents, create_swarm(agents), approve=True, current_state={"automatic_approval": True})
    return text, measurement


def main() -> None:
    arguments = argparse.ArgumentParser()
    arguments.add_argument("--rounds", type=int, default=1)
    rounds = arguments.parse_args().rounds

    measures, accuracies = [], []
    for round_number in range(1, rounds + 1):
        for name, resolve in [("swarm", swarm), ("graph", network_graph.resolve)]:
            print(f"\n=== {name}, round {round_number}")
            text, measurement = resolve()
            measurement.label = f"{name} #{round_number}"
            measures.append(measurement)
            accuracies.append(f"{measurement.label:<12} accuracy {accuracy(text)}")
    print()
    print("\n".join(accuracies))
    print()
    print(table(measures))


if __name__ == "__main__":
    main()
