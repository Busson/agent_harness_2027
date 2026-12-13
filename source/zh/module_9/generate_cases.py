"""使用 Strands Evals 的 ExperimentGenerator 生成一组测试用例。

生成器接收上下文（数据和工具），并返回包含输入、预期输出和预期轨迹的测试用例，
以及供评审器使用的评分标准。结果将写入 experiments/raw_generated.json。它不会直接
进入 CI：请逐个审查测试用例，并将审查后的版本写入 experiments/support.json。

    python generate_cases.py            # 10 个测试用例
    python generate_cases.py --cases 4
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE / "subagents"))

from pydantic import create_model  # noqa: E402
from strands_evals.evaluators import OutputEvaluator  # noqa: E402
from strands_evals.generators import ExperimentGenerator  # noqa: E402

from common.metrics import Stopwatch  # noqa: E402
from common.models import build_model  # noqa: E402
from data import SHIPPING, ORDERS  # noqa: E402

CONTEXT = f"""在线商店的客户支持智能体，使用简体中文。
工具：
- consult_order(order_id)：订单状态、商品、付款信息（订单系统）。
- consult_freight(order_id)：当前时限、货运状态和运费金额（承运商）。
- reschedule_delivery(order_id, new_date)：拒绝已交付的订单，以及不允许改期的承运商。
规则：交付时限仅以承运商的信息为准（consult_freight）。
订单：{json.dumps(ORDERS, ensure_ascii=False)}
货运：{json.dumps(SHIPPING, ensure_ascii=False)}"""

TASK = ("回答客户关于订单、时限、延迟、运费和重新安排交付的问题，"
          "只能使用工具中的数据。")


async def main(n: int) -> None:
    generator = ExperimentGenerator[str, str](
        str, str,
        include_expected_output=True,
        include_expected_trajectory=True,
        model=build_model(),
    )
    # 在版本 1.13.2 中，生成器会忽略 trajectory_type，并将轨迹声明为
    # list[Any]。OpenAI 的严格结构化输出会拒绝此 schema（“schema
    # must have a 'type' key”），因此不会生成任何测试用例。解决方法：使用 list[str]
    # 重新创建测试用例的内部模型。
    generator._Case = create_model("_Case", name=(str, ...), input=(str, ...),
                                 expected_output=(str, ...), expected_trajectory=(list[str], ...))
    with Stopwatch() as c:
        experiment = await generator.from_context_async(
            CONTEXT, TASK, num_cases=n, evaluator=OutputEvaluator)
    output_data = HERE / "experiments" / "raw_generated.json"
    output_data.parent.mkdir(exist_ok=True)
    experiment.to_file(str(output_data))
    print(f"{len(experiment.cases)} 个测试用例，耗时 {c.seconds:.1f} 秒 -> {output_data.relative_to(HERE)}")
    for case in experiment.cases:
        print(f"\n[{case.name}] {case.input}\n  预期：{case.expected_output}\n"
              f"  轨迹：{case.expected_trajectory}")
    scoring_rubric = getattr(experiment.evaluators[0], "rubric", None)
    print(f"\n生成的评分标准：\n{scoring_rubric}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cases", type=int, default=10)
    asyncio.run(main(p.parse_args().cases))
