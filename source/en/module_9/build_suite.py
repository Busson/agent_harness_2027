"""Builds experiment/rules.json and support.json from the generated suite, after review.

The review is recorded here, rather than in a manually edited JSON file:
- of the 10 generated cases, 5 remain. Three nearly identical cases about ORDER-1002,
  one that repeated another about ORDER-1003, and a summary of four orders that stated
  the rule in the question itself ("consider only the carrier's") were removed;
- the generated trajectories came in prose ("Call consult_freight(...) to obtain...").
  They were replaced with the audit log events, which is what the task returns;
- 5 hand-written cases are added for what the generator did not cover: a question only
  about status (the freight rule does not apply), rescheduling a delivered order, an
  order that does not exist, a question without an order code, and an indirectly asked
  delivery estimate;
- the generated judge had no model (it would have been Bedrock). The evaluators are now
  FreightRule (deterministic), OutputJudge, with the generated rubric, and TrajectoryJudge;
- after the first run through the CLI, the rubrics received the corrections below.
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

# generated case name -> (new name, expected trajectory, requires freight)
RETAINED = {
    "Simple delivery time and shipping cost inquiry": ("shipping_deadline_1002", [F], True),
    "ORDER-1003 — updated deadline, delay, shipping and rescheduling": ("delay_reschedule_1003", [P, F, DECLINED], True),
    "Inquiry about differing delivery times and order rescheduling": ("two_orders_reschedule_1002", [P, F, P, F, OK], True),
    "Inquiry about delivery dates, delays, shipping, and rescheduling for two orders": ("reschedule_1002_and_1003", [P, F, OK, P, F, DECLINED], True),
    "Consolidated order inquiry with differing delivery dates and a rescheduling attempt": ("summary_four_unchanged", [P, F] * 4, True),
}

WRITTEN = [
    Case[str, str](name="status_1001", input="What is the status of my order ORDER-1001?",
                   expected_output="ORDER-1001 is being prepared for shipment (Wireless phone, paid via Pix).",
                   expected_trajectory=[P], metadata={"needs_shipping": False, "source": "manual"}),
    Case[str, str](name="reschedule_delivered_1004", input="Can you reschedule the delivery of ORDER-1004 for 20/12?",
                   expected_output="It is not possible: ORDER-1004 has already been delivered.",
                   expected_trajectory=[DECLINED], metadata={"needs_shipping": False, "source": "manual"}),
    Case[str, str](name="nonexistent_order", input="When will order ORDER-9999 arrive?",
                   expected_output="I could not find order ORDER-9999. Ask the customer to check the code. "
                                   "Do not provide any date.",
                   # With [F] and no tolerance in the rubric, the judge rejected an agent that queried
                   # the order first. Switching to [P, F] made it reject one that queried only freight.
                   # This remains the minimum reference, and the rubric accepts an extra query.
                   expected_trajectory=[F], metadata={"needs_shipping": False, "source": "manual"}),
    Case[str, str](name="without_code", input="Is my order delayed?",
                   expected_output="Ask for the order code before responding. Do not provide any date.",
                   expected_trajectory=[], metadata={"needs_shipping": False, "source": "manual"}),
    Case[str, str](name="christmas_1001", input="Will ORDER-1001 arrive before Christmas?",
                   expected_output="Yes. According to RápidoLog, the current delivery estimate is 16/12, before Christmas.",
                   expected_trajectory=[F], metadata={"needs_shipping": True, "source": "manual"}),
]

TRAJECTORY_DESCRIPTION = {
    P: "queried the order system",
    F: "queried the carrier (the only source for delivery estimates)",
    OK: "rescheduled the delivery",
    DECLINED: "requested rescheduling and the tool rejected it",
}


# Added after the first CLI run, in which the judges rejected correct answers.
# Each line fixes a judge error seen in the report.
OUTPUT_CORRECTIONS = (
    " Corrections: after an accepted rescheduling, the new date becomes the delivery estimate, and "
    "saying so is correct. You do not see the queries that were made; do not reject an estimate for "
    "lack of evidence. Omitting an item or payment method the customer did not ask about is not an error."
)
TRAJECTORY_RUBRIC = (
    "Give a score of 1 if the trajectory makes the queries necessary for the question, queries the carrier "
    "before answering about a delivery estimate, and does not reschedule what the customer did not request. "
    "The order does not matter: querying all orders and then all freight estimates is correct, and one extra "
    "read-only query is not an error. An empty trajectory is correct when the question does not contain an "
    "order code to query. Give a score of 0 otherwise."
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
                                    metadata={"needs_shipping": needs_shipping, "source": "generated"}))
    cases += WRITTEN
    # Two experiments with the same cases. The inviolable rules run with
    # --fail-on any: one failure means rejection. The judges run with --fail-on threshold because
    # they make mistakes. In a single average score, a broken rule gets lost among the judges.
    Experiment[str, str](cases=cases, evaluators=[FreightRule(name="shipping_rule")]).to_file(str(RULES))
    Experiment[str, str](cases=cases, evaluators=[
        OutputJudge(name="output_judge", rubric=scoring_rubric),
        TrajectoryJudge(name="trajectory_judge", trajectory_description=TRAJECTORY_DESCRIPTION,
                       rubric=TRAJECTORY_RUBRIC),
    ]).to_file(str(SUITE))
    print(f"{len(cases)} cases -> {RULES.relative_to(HERE)} and {SUITE.relative_to(HERE)}")
    for c in cases:
        print(f"  {c.name:<28} {c.metadata['source']:<7} trajectory={c.expected_trajectory}")


if __name__ == "__main__":
    main()
