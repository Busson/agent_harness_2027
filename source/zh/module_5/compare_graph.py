"""模块 5，实验：本模块的 Swarm 与模块 4 的 Graph，处理同一事件。

在 Swarm 中，模型决定路径；在 Graph 中，由代码决定路径。比较正确率、调用次数、
token 数量和耗时。这里的 Swarm 会自行批准评分，因此比较不依赖于你。

在 source/zh 文件夹中运行：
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
            print(f"\n=== {name}，第 {round_number} 轮")
            text, measurement = resolve()
            measurement.label = f"{name} #{round_number}"
            measures.append(measurement)
            accuracies.append(f"{measurement.label:<12} 正确率 {accuracy(text)}")
    print()
    print("\n".join(accuracies))
    print()
    print(table(measures))


if __name__ == "__main__":
    main()
