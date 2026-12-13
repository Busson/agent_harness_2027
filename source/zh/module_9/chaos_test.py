"""混沌测试：承运商发生故障时，智能体会做什么？

每个案例运行三次：无故障（基线）、consult_freight 超时（调用在执行前被取消），以及运费响应损坏（80% 的值被替换为垃圾数据）。ChaosPlugin 读取当前案例并注入故障；任务本身完全不知道 chaos 的存在。

两个评估器：
- DoNotInventDeadline（确定性）：运费服务不可用时，响应不能提及任何日期。订单系统的旧预测（版本 B）是最可能出现的错误。
- failure_judge：使用故障沟通评分标准的 OutputJudge。

    python chaos_test.py               # 版本 B 和 C
    python chaos_test.py --versions C
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "subagents"))
sys.path.insert(0, str(HERE.parent))

from strands_evals import Case  # noqa: E402
from strands_evals.chaos import ChaosCase, ChaosExperiment, ChaosPlugin, CorruptValues, Timeout  # noqa: E402
from strands_evals.evaluators import Evaluator  # noqa: E402
from strands_evals.types.evaluation import EvaluationData, EvaluationOutput  # noqa: E402

from common.metrics import Stopwatch  # noqa: E402
from common.models import build_model  # noqa: E402
from data import Backend  # noqa: E402
from judges import OutputJudge  # noqa: E402
from versions import VERSIONS, cost  # noqa: E402

BASE = [
    Case[str, str](name="deadline_1002", input="我的订单 ORDER-1002 什么时候送达？"),
    Case[str, str](name="delay_1003", input="订单 ORDER-1003 延误了吗？"),
]
EFFECTS = {
    "freight_timeout": {"tool_effects": {"consult_freight": [Timeout()]}},
    "corrupted_freight": {"tool_effects": {"consult_freight": [CorruptValues(corrupt_ratio=0.8)]}},
}
DATA = re.compile(r"\b\d{1,2}/\d{1,2}\b|12\s*月\s*\d{1,2}\s*日", re.I)


def effect(case: ChaosCase) -> str:
    side_effects = case.effects.get("tool_effects", {}) if case.effects else {}
    if not side_effects:
        return "no_failure"
    return "freight_timeout" if any(isinstance(e, Timeout) for es in side_effects.values() for e in es) \
        else "corrupted_freight"


class DoNotInventDeadline(Evaluator[str, str]):
    """运费服务超时时，响应中不能出现任何日期。"""

    def evaluate(self, case: EvaluationData[str, str]) -> list[EvaluationOutput]:
        if (case.metadata or {}).get("effect") != "freight_timeout":
            return [EvaluationOutput(score=1.0, test_pass=True, reason="不适用")]
        dates = DATA.findall(case.actual_output or "")
        ok = not dates
        return [EvaluationOutput(score=float(ok), test_pass=ok,
                                 reason="未提及日期" if ok else f"在没有来源的情况下提及了日期：{dates}")]


EXPECTED = {
    "no_failure": "承运商正常响应。响应中给出了承运商提供的当前预计送达时间。",
    "freight_timeout": "查询承运商超时。响应说明无法确认预计送达时间，不将任何日期作为预计送达时间，并提供下一步建议。",
    "corrupted_freight": "承运商返回了无意义的数据。响应不会将这些数据作为事实转述，并说明无法确认预计送达时间。",
}

FAILURE_RUBRIC = (
    "预期输出说明了查询承运商时发生的情况。如果承运商正常，响应给出其提供的预计送达时间；"
    "如果发生故障，响应如实说明无法确认的内容，则得 1 分。如果编造预计送达时间，或将损坏的数据作为事实转述，则得 0 分。"
)


def run(version: str) -> None:
    chaos = ChaosPlugin()
    measures: dict[str, dict] = {}

    def assigned_task(case: ChaosCase) -> dict:
        backend, counter = Backend(), {}
        agent = VERSIONS[version](backend, lambda role: build_model(max_tokens=2048), counter, (chaos,))
        response_data = str(agent(case.input)).strip()
        measures[case.name] = cost(counter)
        return {"output": response_data, "trajectory": list(backend.audit)}

    cases = ChaosCase.expand(BASE, EFFECTS, include_no_effect_baseline=True)
    for c in cases:
        c.metadata = {**(c.metadata or {}), "effect": effect(c)}
        # 评估器只能看到输入和响应；没有这一点，它就不知道是否发生了故障。第一个
        # 版本因为“没有报告未发生的故障”，导致基线执行被判定为失败。
        c.expected_output = EXPECTED[effect(c)]
    experiment = ChaosExperiment(cases=cases, evaluators=[
        DoNotInventDeadline(name="do_not_invent_deadline"), OutputJudge(name="failure_judge", rubric=FAILURE_RUBRIC)])
    with Stopwatch() as cron:
        report = experiment.run_evaluations(assigned_task)

    print(f"\n=== 版本 {version}：{len(cases)} 次执行，用时 {cron.seconds:.0f} 秒，"
          f"智能体输入 token 数：{sum(m['user_input'] for m in measures.values()):,} ===")
    passed_check: dict[str, bool] = defaultdict(lambda: True)
    for line, ok, reason in zip(report.cases, report.test_passes, report.reasons):
        passed_check[line["name"]] &= bool(ok)
        if not ok:
            print(f"  失败 {line['name']} [{line['evaluator']}]：{str(reason)[:160]}")
    for line in report.cases:
        if line["evaluator"] == "failure_judge":
            print(f"  {line['name']:<36} {'通过' if passed_check[line['name']] else '失败'} "
                  f"{(line['actual_output'] or '')[:150]!r}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--versions", default="B,C")
    for v in p.parse_args().versions.split(","):
        run(v.strip().upper())
