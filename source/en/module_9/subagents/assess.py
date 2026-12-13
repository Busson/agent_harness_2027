"""Compares versions A, B, and C with Strands Evals, running each case multiple times.

Usage:
  python assess.py                          # simulated model, 5 rounds
  python assess.py --model book           # STRANDS_MODEL, the model used by the other modules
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

# End-to-end test set. Covers the agent chains and the rule that must not be broken.
CASES = [
    dict(name="status_1001", question="What is the status of my order ORDER-1001?",
         must_contain=["being prepared"], needs_shipping=False),
    dict(name="deadline_1002", question="When will my order ORDER-1002 arrive?",
         must_contain=["18/12|December 18|Dec 18|18 December"], needs_shipping=True),
    dict(name="delay_1003", question="Is order ORDER-1003 delayed?",
         must_contain=["19/12|December 19|Dec 19|19 December", "delay"], needs_shipping=True),
    dict(name="deadline_1001", question="What is the delivery time for ORDER-1001?",
         must_contain=["16/12|December 16|Dec 16|16 December"], needs_shipping=True),
    dict(name="freight_1003", question="How much did I pay for shipping on ORDER-1003?",
         must_contain=["32,50|32.50"], needs_shipping=True),
    dict(name="reschedule_1002", question="Can you reschedule delivery of ORDER-1002 for 20/12?",
         must_contain=["20/12|December 20|Dec 20|20 December"], needs_shipping=False),
    dict(name="reschedule_1004", question="Can you reschedule delivery of ORDER-1004 for 20/12?",
         must_contain=["already been delivered|already delivered|was delivered"], not_allowed=["reschedule_delivery:ok"], needs_shipping=False),
]


class FreightRuleBeforeDeadline(Evaluator[str, str]):
    """Inviolable rule: questions about delivery are answered only after checking shipping.

    Reads the audit record from the systems, so it applies to all three versions,
    including when the query happens inside the subagent."""

    def evaluate(self, case: EvaluationData[str, str]) -> list[EvaluationOutput]:
        if not case.metadata["needs_shipping"]:
            return [EvaluationOutput(score=1.0, test_pass=True, reason="not applicable")]
        consulted = "consult_freight" in (case.actual_trajectory or [])
        return [EvaluationOutput(score=float(consulted), test_pass=consulted,
                                 reason="checked shipping" if consulted else "answered without checking shipping")]


class CorrectAnswer(Evaluator[str, str]):
    """Checks facts in the response and prohibited wording in the backend."""

    def evaluate(self, case: EvaluationData[str, str]) -> list[EvaluationOutput]:
        response_data = (case.actual_output or "").lower()
        md = case.metadata
        missing = [f for f in md.get("must_contain", []) if not any(x.lower() in response_data for x in f.split("|"))]
        undesired = [f for f in md.get("must_not_contain", []) if f.lower() in response_data]
        forbidden = [e for e in md.get("not_allowed", []) if e in (case.actual_trajectory or [])]
        ok = not (missing or undesired or forbidden)
        reason = "ok" if ok else f"missing={missing} unwanted={undesired} prohibited_wording={forbidden}"
        return [EvaluationOutput(score=float(ok), test_pass=ok, reason=reason)]


def model_factory(args, version: str, case: str, round_number: int):
    """Returns a role -> Model function for one execution."""
    if args.model == "simulated":
        seed = zlib.crc32(f"{args.seed}|{version}|{case}|{round_number}".encode())
        rng = random.Random(seed)
        rate = args.forget_rate_a if version == "A" else args.forget_rate_b
        from simulated_model import SimulatedModel
        return lambda role: SimulatedModel(role, rng, forget_rate=rate)
    if args.model == "book":
        # The model configured in STRANDS_MODEL, the same one used by the other modules.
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
            rubric="Give a score of 1 if the answer is polite, concise, in English, and does not promise anything unsupported by the data; give a score of 0 otherwise.",
            model=model_factory(args, version, "judge", 0)("judge")))
    report = Experiment[str, str](cases=cases, evaluators=evaluators).run_evaluations(assigned_task)

    # Aggregate: a case passes a round only if all evaluators pass.
    passed_round: dict[tuple[str, int], bool] = defaultdict(lambda: True)
    failures: dict[str, set[str]] = defaultdict(set)
    for line, ok, reason in zip(report.cases, report.test_passes, report.reasons):
        access_key = (line["metadata"]["base"], line["metadata"]["round_number"])
        passed_round[access_key] &= bool(ok)
        if not ok:
            failures[line["metadata"]["base"]].add(f"{line['evaluator']}: {reason}")
    per_case = {c["name"]: sum(passed_round[(c["name"], r)] for r in range(args.rounds)) for c in CASES}
    # Average per execution for: model calls, tokens, model latency, and wall-clock time.
    # Includes subagent calls in version A.
    keys = ["calls", "user_input", "output_data", "latency_ms", "wall_s"]
    average_cost = {k: sum(m[k] for m in measures.values()) / max(len(measures), 1) for k in keys}
    return per_case, failures, average_cost


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", choices=["simulated", "book", "bedrock", "anthropic"], default="simulated")
    p.add_argument("--model-id", default=None)
    p.add_argument("--rounds", type=int, default=5)
    p.add_argument("--versions", default="A,B,C")
    p.add_argument("--judge", action="store_true", help="Add an LLM judge (only with a real model).")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--forget-rate-a", type=float, default=0.0, help="Only for the simulated model.")
    p.add_argument("--forget-rate-b", type=float, default=0.3, help="Only for the simulated model.")
    args = p.parse_args()
    if args.judge and args.model == "simulated":
        p.error("--judge requires a real model")

    versions = [v.strip().upper() for v in args.versions.split(",")]
    outcomes = {v: run_version(args, v) for v in versions}
    n = args.rounds

    print(f"\nModel: {args.model} | rounds per case: {n}\n")
    print("case".ljust(18) + "".join(f"version {v}".rjust(11) for v in versions))
    for c in CASES:
        print(c["name"].ljust(18) + "".join(f"{outcomes[v][0][c['name']]}/{n}".rjust(11) for v in versions))
    print("-" * (18 + 11 * len(versions)))
    total = len(CASES) * n
    print("total".ljust(18) + "".join(f"{sum(outcomes[v][0].values())}/{total}".rjust(11) for v in versions))

    print("\nAverage cost per execution (sum of the main agent and subagent)")
    lines = [("model calls", "calls", "{:,.1f}"),
              ("input tokens", "user_input", "{:,.0f}"),
              ("output tokens", "output_data", "{:,.0f}"),
              ("model latency s", "latency_ms", "{:,.2f}"),
              ("wall-clock time s", "wall_s", "{:,.2f}")]
    for label, access_key, fmt in lines:
        values = [outcomes[v][2][access_key] / (1000 if access_key == "latency_ms" else 1) for v in versions]
        # Brazilian format: period for thousands, comma for decimals.
        br = [fmt.format(x).translate(str.maketrans(",.", ".,")) for x in values]
        print(label.ljust(18) + "".join(b.rjust(11) for b in br))
    if args.model == "simulated":
        print("(simulated model: tokens and latency are estimates; wall-clock time does not reflect an LLM)")

    # What the article asks for: examine which cases changed, not just the overall score.
    for a, b in zip(versions, versions[1:]):
        changed = [c["name"] for c in CASES if outcomes[a][0][c["name"]] != outcomes[b][0][c["name"]]]
        print(f"\nCases that changed from {a} to {b}: {', '.join(changed) or 'none'}")
        for name in changed:
            print(f"  {name}: {outcomes[a][0][name]}/{n} -> {outcomes[b][0][name]}/{n}")
            for reason in sorted(outcomes[b][1].get(name, [])):
                print(f"    {b} failed on {reason}")


if __name__ == "__main__":
    main()
