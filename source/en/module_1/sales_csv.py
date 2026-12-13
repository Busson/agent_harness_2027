"""Module 1, lab: questions about a sales CSV.

The agent has its own tool that queries the CSV, returns the answer in a
fixed schema (structured output), and runs with two different providers,
without changing anything besides the model.

Run from the source/en folder:
    python -m module_1.sales_csv
    python -m module_1.sales_csv "Which region sold the most notebooks in March?"

The second provider comes from STRANDS_MODEL_ALT (for example openai/gpt-5.6-luna).
Without it, the script runs only with STRANDS_MODEL.
"""

import csv
import os
import sys
from collections import defaultdict
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field
from strands import Agent, tool

from common.metrics import Stopwatch, take_measurement, table
from common.models import build_model, model_label

CSV = Path(__file__).parent / "data" / "sales.csv"


def _lines() -> list[dict]:
    with CSV.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


@tool
def summarize_sales(
    group_by: Literal["region", "product", "month"],
    month: int | None = None,
    product: str | None = None,
) -> dict:
    """Adds up sales revenue (quantity x price) for 2026, grouped by a field.

    Use for any question about revenue, rankings, or comparisons between
    regions, products, or months. Returns the total for each group, from highest to lowest.

    Args:
        group_by: Grouping field.
        month: Filters a month in 2026, from 1 to 6. Omit for the entire semester.
        product: Filters a product: Notebook, Monitor, Keyboard, Mouse, or Headset.
    """
    totals: dict[str, float] = defaultdict(float)
    for line in _lines():
        month_line = int(line["calendar_date"][5:7])
        if month and month_line != month:
            continue
        if product and line["product"].lower() != product.lower():
            continue
        access_key = str(month_line) if group_by == "month" else line[group_by]
        totals[access_key] += int(line["quantity"]) * float(line["unit_price"])
    ordered = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    return {"total_by_group": [{"group": g, "revenue": round(v, 2)} for g, v in ordered]}


class SalesResponse(BaseModel):
    """Fixed response returned by the agent, regardless of the model."""

    response_data: str = Field(description="Answer in one sentence, in English.")
    main_value: float | None = Field(description="The number that answers the question, in reals.")
    cited_groups: list[str] = Field(description="Regions, products, or months mentioned in the answer.")


def ask(spec: str, question: str):
    agent = Agent(
        model=build_model(spec),
        system_prompt="You analyze sales. Use the tool before answering; never make up numbers.",
        tools=[summarize_sales],
        callback_handler=None,  # no streaming in the terminal: only the final result
    )
    with Stopwatch() as c:
        outcome = agent(question, structured_output_model=SalesResponse)
    return outcome, c.seconds


if __name__ == "__main__":
    question = sys.argv[1] if len(sys.argv) > 1 else "Which region had the highest revenue in the semester, and how much?"
    models = [model_label()]
    if os.environ.get("STRANDS_MODEL_ALT"):
        models.append(os.environ["STRANDS_MODEL_ALT"])

    measures = []
    for spec in models:
        outcome, seconds = ask(spec, question)
        output_data: SalesResponse = outcome.structured_output
        print(f"\n[{spec}]\n{output_data.model_dump_json(indent=2)}")
        measures.append(take_measurement(spec, outcome, seconds))

    print("\n" + table(measures))
