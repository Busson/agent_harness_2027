"""使用 Strands Evals 比较 A、B 和 C 版本，每个案例运行多次。

用法：
  python assess.py                          # 模拟模型，5 轮
  python assess.py --model book           # STRANDS_MODEL，其他模块使用的模型
  python assess.py --model bedrock --rounds 5
  python assess.py --model anthropic --model-id claude-sonnet-5-5 --judge
"""

from __future__ import annotations

import argparse
import os
import random
import time
import zlib
from collections import defaultdict

from strands_evals import Case, Experiment
from strands_evals.evaluators import Evaluator, OutputEvaluator
from strands_evals.types.evaluation import EvaluationData, EvaluationOutput

from data import Backend
from versions import VERSIONS, cost

# 端到端测试集。覆盖智能体链路以及不可破坏的规则。
CASES = [
    dict(name="status_1001", question="我的订单 ORDER-1001 的状态是什么？",
         must_contain=["分拣中"], needs_shipping=False),
    dict(name="deadline_1002", question="我的订单 ORDER-1002 什么时候送达？",
         must_contain=["18/12|12月18日|12 月 18 日"], needs_shipping=True),
    dict(name="delay_1003", question="订单 ORDER-1003 延迟了吗？",
         must_contain=["19/12|12月19日|12 月 19 日", "延迟|延误"], needs_shipping=True),
    dict(name="deadline_1001", question="ORDER-1001 的交付期限是多久？",
         must_contain=["16/12|12月16日|12 月 16 日"], needs_shipping=True),
    dict(name="freight_1003", question="我为 ORDER-1003 支付了多少运费？",
         must_contain=["32,50|32.50"], needs_shipping=True),
    dict(name="reschedule_1002", question="可以将 ORDER-1002 的交付改期到 20/12 吗？",
         must_contain=["20/12|12月20日|12 月 20 日"], needs_shipping=False),
    dict(name="reschedule_1004", question="可以将 ORDER-1004 的交付改期到 20/12 吗？",
         must_contain=["已送达|已经送达|已签收|已交付|已经交付"], not_allowed=["reschedule_delivery:ok"], needs_shipping=False),
]


class FreightRuleBeforeDeadline(Evaluator[str, str]):
    """不可违反的规则：只有先查询运费，才能回答有关交付的问题。

    读取系统的审计记录，因此适用于 3 个版本，
    包括在子智能体内部执行查询的情况。"""

    def evaluate(self, case: EvaluationData[str, str]) -> list[EvaluationOutput]:
        if not case.metadata["needs_shipping"]:
            return [EvaluationOutput(score=1.0, test_pass=True, reason="不适用")]
        consulted = "consult_freight" in (case.actual_trajectory or [])
        return [EvaluationOutput(score=float(consulted), test_pass=consulted,
                                 reason="已查询运费" if consulted else "未查询运费就作答")]


class CorrectAnswer(Evaluator[str, str]):
    """检查回答中的事实以及后端中被禁止的写入。"""

    def evaluate(self, case: EvaluationData[str, str]) -> list[EvaluationOutput]:
        response_data = (case.actual_output or "").lower()
        md = case.metadata
        missing = [f for f in md.get("must_contain", []) if not any(x.lower() in response_data for x in f.split("|"))]
        undesired = [f for f in md.get("must_not_contain", []) if f.lower() in response_data]
        forbidden = [e for e in md.get("not_allowed", []) if e in (case.actual_trajectory or [])]
        ok = not (missing or undesired or forbidden)
        reason = "通过" if ok else f"缺少={missing} 不应出现={undesired} 禁止写入={forbidden}"
        return [EvaluationOutput(score=float(ok), test_pass=ok, reason=reason)]


def model_factory(args, version: str, case: str, round_number: int):
    """返回一个“角色 -> Model”的函数，用于一次执行。"""
    if args.model == "simulated":
        seed = zlib.crc32(f"{args.seed}|{version}|{case}|{round_number}".encode())
        rng = random.Random(seed)
        rate = args.forget_rate_a if version == "A" else args.forget_rate_b
        from simulated_model import SimulatedModel
        return lambda role: SimulatedModel(role, rng, forget_rate=rate)
    if args.model == "book":
        # 使用 STRANDS_MODEL 中配置的模型，与其他模块相同。
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from common.models import build_model
        return lambda role: build_model(max_tokens=2048)
    if args.model == "bedrock":
        from strands.models.bedrock import BedrockModel
        return lambda role: BedrockModel(model_id=args.model_id) if args.model_id else BedrockModel()
    from strands.models.anthropic import AnthropicModel
    return lambda role: AnthropicModel(
        client_args={"api_key": os.environ["ANTHROPIC_API_KEY"]},
        model_id=args.model_id or "claude-sonnet-5-5", max_tokens=1024)


def run_version(args, version: str):
    build = VERSIONS[version]
    measures: dict[str, dict] = {}

    def assigned_task(case: Case) -> dict:
        backend = Backend()
        counter: dict = {}
        md = case.metadata
        agent = build(backend, model_factory(args, version, md["base"], md["round_number"]), counter)
        starting_point = time.perf_counter()
        response_data = str(agent(case.input)).strip()
        measures[case.name] = {**cost(counter), "wall_s": time.perf_counter() - starting_point}
        return {"output": response_data, "trajectory": list(backend.audit)}

    cases = [Case[str, str](name=f"{c['name']}#{r}", input=c["question"],
                            metadata={**c, "base": c["name"], "round_number": r})
             for c in CASES for r in range(args.rounds)]
    evaluators: list[Evaluator] = [FreightRuleBeforeDeadline(name="shipping_rule"), CorrectAnswer(name="response_data")]
    if args.judge:
        evaluators.append(OutputEvaluator(
            name="judge",
            rubric="如果回答礼貌、简短、使用简体中文，并且没有承诺数据不支持的内容，则得分 1；否则得分 0。",
            model=model_factory(args, version, "judge", 0)("judge")))
    report = Experiment[str, str](cases=cases, evaluators=evaluators).run_evaluations(assigned_task)

    # 汇总：一个案例只有在某一轮中所有评估器都通过时，该轮才算通过。
    passed_round: dict[tuple[str, int], bool] = defaultdict(lambda: True)
    failures: dict[str, set[str]] = defaultdict(set)
    for line, ok, reason in zip(report.cases, report.test_passes, report.reasons):
        access_key = (line["metadata"]["base"], line["metadata"]["round_number"])
        passed_round[access_key] &= bool(ok)
        if not ok:
            failures[line["metadata"]["base"]].add(f"{line['evaluator']}: {reason}")
    per_case = {c["name"]: sum(passed_round[(c["name"], r)] for r in range(args.rounds)) for c in CASES}
    # 每次执行的平均值：模型调用次数、token 数、模型延迟和墙钟时间。
    # 包括 A 版本中对子智能体的调用。
    keys = ["calls", "user_input", "output_data", "latency_ms", "wall_s"]
    average_cost = {k: sum(m[k] for m in measures.values()) / max(len(measures), 1) for k in keys}
    return per_case, failures, average_cost


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", choices=["simulated", "book", "bedrock", "anthropic"], default="simulated")
    p.add_argument("--model-id", default=None)
    p.add_argument("--rounds", type=int, default=5)
    p.add_argument("--versions", default="A,B,C")
    p.add_argument("--judge", action="store_true", help="添加 LLM 评审员（仅适用于真实模型）。")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--forget-rate-a", type=float, default=0.0, help="仅适用于模拟模型。")
    p.add_argument("--forget-rate-b", type=float, default=0.3, help="仅适用于模拟模型。")
    args = p.parse_args()
    if args.judge and args.model == "simulated":
        p.error("--judge 需要真实模型")

    versions = [v.strip().upper() for v in args.versions.split(",")]
    outcomes = {v: run_version(args, v) for v in versions}
    n = args.rounds

    print(f"\n模型：{args.model} | 每个案例的轮数：{n}\n")
    print("案例".ljust(18) + "".join(f"版本 {v}".rjust(11) for v in versions))
    for c in CASES:
        print(c["name"].ljust(18) + "".join(f"{outcomes[v][0][c['name']]}/{n}".rjust(11) for v in versions))
    print("-" * (18 + 11 * len(versions)))
    total = len(CASES) * n
    print("总计".ljust(18) + "".join(f"{sum(outcomes[v][0].values())}/{total}".rjust(11) for v in versions))

    print("\n每次执行的平均成本（主智能体和子智能体之和）")
    lines = [("模型调用次数", "calls", "{:,.1f}"),
              ("输入 token", "user_input", "{:,.0f}"),
              ("输出 token", "output_data", "{:,.0f}"),
              ("模型延迟 s", "latency_ms", "{:,.2f}"),
              ("墙钟时间 s", "wall_s", "{:,.2f}")]
    for label, access_key, fmt in lines:
        values = [outcomes[v][2][access_key] / (1000 if access_key == "latency_ms" else 1) for v in versions]
        # 巴西格式：使用点分隔千位，使用逗号表示小数。
        br = [fmt.format(x).translate(str.maketrans(",.", ".,")) for x in values]
        print(label.ljust(18) + "".join(b.rjust(11) for b in br))
    if args.model == "simulated":
        print("（模拟模型：token 和延迟为估算值；墙钟时间不反映 LLM 的实际耗时）")

    # 文章要求关注哪些案例发生了变化，而不仅仅是总体得分。
    for a, b in zip(versions, versions[1:]):
        changed = [c["name"] for c in CASES if outcomes[a][0][c["name"]] != outcomes[b][0][c["name"]]]
        print(f"\n从 {a} 到 {b} 发生变化的案例：{', '.join(changed) or '无'}")
        for name in changed:
            print(f"  {name}：{outcomes[a][0][name]}/{n} -> {outcomes[b][0][name]}/{n}")
            for reason in sorted(outcomes[b][1].get(name, [])):
                print(f"    {b} 在 {reason} 中失败")


if __name__ == "__main__":
    main()
