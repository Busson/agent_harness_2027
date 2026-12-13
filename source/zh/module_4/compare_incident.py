"""模块 4，实验：使用智能体作为工具和 Graph 处理同一事件。

比较正确率、模型调用次数、token 数量和耗时。使用 --rounds N 时，每种模式重复 N
次：单轮结果说明不了太多问题，因为每次执行的耗时和 token 数量都会有所不同。

请在 source/zh 文件夹中运行：
    python -m module_4.compare_incident
    python -m module_4.compare_incident --rounds 3
"""

import argparse

from common.metrics import table
from module_4 import agents_as_tools, network_graph
from module_4.incident import accuracy

PATTERNS = {"智能体作为工具": agents_as_tools.resolve, "Graph": network_graph.resolve}


def main() -> None:
    arguments = argparse.ArgumentParser()
    arguments.add_argument("--rounds", type=int, default=1)
    rounds = arguments.parse_args().rounds

    measures, accuracies = [], []
    for round_number in range(1, rounds + 1):
        for name, resolve in PATTERNS.items():
            print(f"\n=== {name}，第 {round_number} 轮")
            text, measurement = resolve()
            measurement.label = f"{name} #{round_number}"
            measures.append(measurement)
            accuracies.append(f"{measurement.label:<28} 正确率 {accuracy(text)}")
    print()
    print("\n".join(accuracies))
    print()
    print(table(measures))


if __name__ == "__main__":
    main()
