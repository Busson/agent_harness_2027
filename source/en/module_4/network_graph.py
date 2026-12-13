"""Module 4, pattern 3: Graph.

The path is declared in advance as nodes and edges:

    triage ──┬── log_analyst ─────┐
              ├── metrics_analyst ─┼── diagnosis
              └── change_analyst ─┘

The three analysts do not depend on one another, so they run in parallel. Each node receives the
original task and the output of the nodes it depends on. No one decides the path at
runtime: it is the same in every run, except for conditional edges (see trio_app.py).

Run from the source/en folder:
    python -m module_4.network_graph
"""

from strands import Agent
from strands.multiagent import GraphBuilder

from common.metrics import Stopwatch, model_calls, take_measurement
from common.models import build_model
from module_4.incident import SPECIALISTS, TASK, accuracy, read_alert, runbook_read


def create_graph():
    triage = Agent(
        name="triage",
        model=build_model(),
        system_prompt="You triage incidents. Read the alert and the runbook and summarize the symptom, "
        "start time, and severity in up to 6 lines.",
        tools=[read_alert, runbook_read],
        callback_handler=None,
    )
    analysts = [
        Agent(name=name, model=build_model(), system_prompt=prompt, tools=tools, callback_handler=None)
        for name, (prompt, tools) in SPECIALISTS.items()
    ]
    diagnosis = Agent(
        name="diagnosis",
        model=build_model(),
        system_prompt="You finalize incident diagnoses. Based on the triage and the analysts' findings, "
        "provide: severity, root cause with evidence, and the first recommended action. Be brief.",
        callback_handler=None,
    )

    builder = GraphBuilder()
    builder.add_node(triage, "triage")
    for analyst in analysts:
        builder.add_node(analyst, analyst.name)
        builder.add_edge("triage", analyst.name)
    builder.add_node(diagnosis, "diagnosis")
    for analyst in analysts:
        builder.add_edge(analyst.name, "diagnosis")
    builder.set_entry_point("triage")
    # Limits: a graph without a loop does not need them, but setting them is good practice.
    builder.set_execution_timeout(300)
    builder.set_max_node_executions(10)
    return builder.build(), [triage, *analysts, diagnosis]


def resolve():
    """Run the pattern and return (response text, measurement)."""
    network_graph, agents = create_graph()
    with Stopwatch() as elapsed_time:
        outcome = network_graph(TASK)
    order = " → ".join(node.node_id for node in outcome.execution_order)
    print(f"execution order: {order}")
    text = str(outcome.results["diagnosis"].result)
    return text, take_measurement("graph", outcome, elapsed_time.seconds, calls=model_calls(agents))


if __name__ == "__main__":
    text, measurement = resolve()
    print(f"\n{text}\n")
    print(f"accuracy: {accuracy(text)}")
    print(measurement.line())
