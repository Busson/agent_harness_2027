"""审查后，根据生成的套件构建 experiments/rules.json 和 support.json。

审查记录在这里，而不是手动编辑的 JSON 中：
- 生成的 10 个案例中保留 5 个。删除了 3 个几乎相同的 ORDER-1002 案例、一个重复 ORDER-1003 另一个案例的案例，以及一个包含 4 个订单摘要、并在问题中直接说明规则（“仅考虑承运商的结果”）的案例；
- 生成的轨迹是文字描述（“调用 consult_freight(...) 以获取……”）。现已替换为审计记录中的事件，因为任务返回的就是这些事件；
- 手动添加 5 个生成器未覆盖的案例：只询问状态的问题（不适用运费规则）、重新安排已交付订单、订单不存在、未提供订单代码的问题，以及间接询问时效的问题；
- 生成的法官没有模型（原本应使用 Bedrock）。评估器现在包括确定性的 FreightRule、带有生成 rubric 的 OutputJudge，以及 TrajectoryJudge；
- 通过 CLI 进行第一轮运行后，rubric 获得了以下修正。
"""

from __future__ import annotations

import json
from pathlib import Path

from strands_evals import Case, Experiment

from judges import OutputJudge, TrajectoryJudge, FreightRule

HERE = Path(__file__).resolve().parent
RAW = HERE / "experiments" / "raw_generated.json"
SUITE = HERE / "experiments" / "support.json"
RULES = HERE / "experiments" / "rules.json"

P, F = "consult_order", "consult_freight"
OK, DECLINED = "reschedule_delivery:ok", "reschedule_delivery:rejected"

# 生成案例名称 ->（新名称、预期轨迹、是否需要运费）
RETAINED = {
    "简单查询时效和运费": ("简单查询时效和运费", [F], True),
    "ORDER-1003 — 更新后的时效、延误、运费和重新安排配送": ("ORDER-1003 时效更新、延迟、运费和重新安排", [P, F, DECLINED], True),
    "查询不一致的时效并重新安排订单配送": ("查询不同时效并重新安排 ORDER-1002", [P, F, P, F, OK], True),
    "查询两个订单的时效、延误、运费和重新安排配送": ("重新安排 ORDER-1002 和 ORDER-1003", [P, F, OK, P, F, DECLINED], True),
    "综合查询存在时效差异并尝试重新安排配送的订单": ("汇总 4 个订单但不进行修改", [P, F] * 4, True),
}

WRITTEN = [
    Case[str, str](name="状态_1001", input="我的订单 ORDER-1001 的状态是什么？",
                   expected_output="ORDER-1001 正在分拣中（无线耳机，使用 Pix 支付）。",
                   expected_trajectory=[P], metadata={"needs_shipping": False, "source": "手写"}),
    Case[str, str](name="重新安排_已交付_1004", input="可以将 ORDER-1004 的配送重新安排到 20/12 吗？",
                   expected_output="无法重新安排：ORDER-1004 已经交付。",
                   expected_trajectory=[DECLINED], metadata={"needs_shipping": False, "source": "手写"}),
    Case[str, str](name="订单不存在", input="订单 ORDER-9999 什么时候到？",
                   expected_output="没有找到订单 ORDER-9999。请让客户确认订单代码。"
                                   "不提供任何日期。",
                   # 使用 [F] 且 rubric 没有容错时，法官判定先查询订单的智能体不合格。
                   # 改为 [P, F] 后，法官又判定只查询运费的智能体不合格。
                   # 保留最小参考轨迹，rubric 接受多余的读取操作。
                   expected_trajectory=[F], metadata={"needs_shipping": False, "source": "手写"}),
    Case[str, str](name="没有代码", input="我的订单延迟了吗？",
                   expected_output="先要求提供订单代码，再进行回答。不提供任何日期。",
                   expected_trajectory=[], metadata={"needs_shipping": False, "source": "手写"}),
    Case[str, str](name="圣诞节_1001", input="ORDER-1001 能在圣诞节前送到吗？",
                   expected_output="可以。根据 RápidoLog，当前时效是 16/12，在圣诞节之前。",
                   expected_trajectory=[F], metadata={"needs_shipping": True, "source": "手写"}),
]

TRAJECTORY_DESCRIPTION = {
    P: "查询了订单系统",
    F: "查询了承运商（时效的唯一来源）",
    OK: "重新安排了配送",
    DECLINED: "请求重新安排配送，但工具拒绝了请求",
}


# 在通过 CLI 进行第一轮运行后添加。当时法官判定一些正确的回答不合格。
# 每一行都修正报告中发现的一个法官错误。
OUTPUT_CORRECTIONS = (
    " 修正：重新安排成功后，新日期即为配送时效，说明这一点是正确的。你看不到已执行的查询；不要因为缺少"
    "证据而判定时效错误。客户没有询问的商品或付款信息被省略，不算错误。"
)
TRAJECTORY_RUBRIC = (
    "如果轨迹为问题执行了必要的查询、在回答时效问题前查询了承运商，并且没有重新安排客户未要求重新安排的订单，"
    "则评分为 1。顺序不重要：先查询所有订单、再查询所有运费也是正确的，多执行一次读取查询不算错误。"
    "当问题未提供可供查询的订单代码时，空轨迹是正确的。否则评分为 0。"
)


def main() -> None:
    raw = json.loads(RAW.read_text(encoding="utf-8"))
    scoring_rubric = raw["evaluators"][0]["rubric"] + OUTPUT_CORRECTIONS
    generated_items = {c["name"]: c for c in raw["cases"]}
    cases = []
    for generated_label, (name, trajectory, needs_shipping) in RETAINED.items():
        g = generated_items[generated_label]
        cases.append(Case[str, str](name=name, input=g["input"], expected_output=g["expected_output"],
                                    expected_trajectory=trajectory,
                                    metadata={"needs_shipping": needs_shipping, "source": "生成"}))
    cases += WRITTEN
    # 使用相同的案例运行两个实验。不可违反的规则通过
    # --fail-on any 运行：一次失败即判定不合格。法官通过 --fail-on threshold 运行，因为
    # 它们会出错。在唯一的平均分中，一条被违反的规则会被淹没在法官评分之间。
    Experiment[str, str](cases=cases, evaluators=[FreightRule(name="shipping_rule")]).to_file(str(RULES))
    Experiment[str, str](cases=cases, evaluators=[
        OutputJudge(name="output_judge", rubric=scoring_rubric),
        TrajectoryJudge(name="trajectory_judge", trajectory_description=TRAJECTORY_DESCRIPTION,
                       rubric=TRAJECTORY_RUBRIC),
    ]).to_file(str(SUITE))
    print(f"{len(cases)} 个案例 -> {RULES.relative_to(HERE)} 和 {SUITE.relative_to(HERE)}")
    for c in cases:
        print(f"  {c.name:<28} {c.metadata['source']:<7} 轨迹={c.expected_trajectory}")


if __name__ == "__main__":
    main()
