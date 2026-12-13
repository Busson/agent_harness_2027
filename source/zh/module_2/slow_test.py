"""模块 2，实验：一个找出最慢测试并解释原因的 harness。

同一任务会在 harness 的不同变体中运行，脚本比较正确率、模型调用次数、token 数量和时间。每个变体只改变一个部分，用于衡量它的价值。

harness 在 module_2/example_repo 中工作：运行 pytest、读取代码并给出回答。shell 会在你的机器上真实执行（模块 8 介绍隔离）。

从 source/zh 文件夹运行：
    python -m module_2.slow_test                         # “complete”变体
    python -m module_2.slow_test without-subagent with-skill  # 任意所需的变体
    python -m module_2.slow_test --every                  # 所有变体，按顺序运行
    python -m module_2.slow_test --list_items                 # 每个变体的改动
"""

import os
import sys
from pathlib import Path

from strands.vended_plugins.todos import Todos
from strands_harness import create_harness

from common.metrics import Stopwatch, take_measurement, table
from common.models import model_label

HERE = Path(__file__).resolve().parent
REPO = HERE / "example_repo"
SKILLS = str(HERE / "skills")

TASK = (
    "找出此代码仓库中最慢的测试并解释原因。"
    "说明测试名称、测得的时间，以及代码中的原因，并给出文件和行号。"
    "不要修改任何文件。"
)
CORRECT_ANSWER = "test_unique_skus_large_catalog"

# 实验的额外部分：将同一个请求分别写成严格规则或目标。
RULES_PROMPT = """强制规则。始终遵守所有规则，不得例外。
1. 始终首先运行：python -m pytest --durations=10 -p node:cacheprovider
2. 绝不读取超过三个文件。
3. 绝不使用互联网。
4. 绝不修改文件。
5. 始终引用原因所在的文件和行号。
6. 始终以两位小数报告秒数。
7. 必须严格回答四行：测试、时间、原因、修复。
8. 不得使用 markdown、列表或粗体。
9. 如果不确定，请写“我不知道”。
10. 绝不将任务委托给其他智能体。"""

OBJECTIVES_PROMPT = """团队希望加快这个项目的测试套件。一份好的回答应指出最慢的测试及其测得的时间和代码中的原因，并给出文件和行号，
使其他人无需重新调查即可修复问题。不要修改任何文件。"""

# 关闭所有会妨碍比较的功能：内存和磁盘上的会话会让某一轮从上一轮中学习；只有请求的变体才会启用 skill。
BASE = {"memory": False, "session": False, "skills": False, "callback_handler": None}

VARIANTS: dict[str, tuple[str, dict]] = {
    "complete": ("harness 的所有默认设置", {}),
    "without-web": ("不使用 web_fetch 和 web_search", {"builtin_tools": {"web_fetch": False, "web_search": False}}),
    "with-skill": ("使用 test-profile skill", {"skills": SKILLS}),
    "without-subagent": ("不使用辅助智能体", {"builtin_tools": {"subagent": False}}),
    "with-tasks": ("使用任务列表（todo_write）", {"plugins": [Todos()]}),
    "model-alt": ("使用 STRANDS_MODEL_ALT 模型", {"model": os.environ.get("STRANDS_MODEL_ALT")}),
    "rules": ("将领域提示词作为严格规则", {"instructions": RULES_PROMPT}),
    "objectives": ("将领域提示词作为目标 + skill", {"instructions": OBJECTIVES_PROMPT, "skills": SKILLS}),
}


def run(name: str):
    _, adjustments = VARIANTS[name]
    options = {**BASE, "model": model_label(), **adjustments}
    if not options["model"]:
        sys.exit("model-alt 变体需要在 .env 中设置 STRANDS_MODEL_ALT。")
    agent = create_harness(**options)
    with Stopwatch() as c:
        outcome = agent(TASK)
    text = str(outcome)
    succeeded = CORRECT_ANSWER in text
    print(f"\n=== {name} ({options['model']})")
    print(text.strip())
    print(f"  工具：{', '.join(outcome.metrics.tool_metrics) or '无'}")
    print(f"  测试是否正确：{'是' if succeeded else '否'}")
    return take_measurement(f"{name} {'ok' if succeeded else 'error'}", outcome, c.seconds)


def main(arguments: list[str]) -> None:
    if "--list_items" in arguments:
        for name, (description, _) in VARIANTS.items():
            print(f"{name:<15} {description}")
        return
    labels = list(VARIANTS) if "--every" in arguments else [a for a in arguments if not a.startswith("-")]
    labels = labels or ["complete"]
    unknowns = [n for n in labels if n not in VARIANTS]
    if unknowns:
        sys.exit(f"未知变体：{', '.join(unknowns)}。请查看 --list_items。")

    os.chdir(REPO)  # shell 和文件工具都从这里开始工作
    measures = [run(name) for name in labels]
    print("\n" + table(measures))


if __name__ == "__main__":
    main(sys.argv[1:])
