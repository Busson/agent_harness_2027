"""模块 1，实验：关于销售 CSV 的问题。

智能体有一个专用工具，用于查询 CSV，按照固定 schema 返回答案（结构化输出），
并使用两个不同的提供商运行，除了模型之外无需更改任何内容。

请在 source/zh 文件夹中运行：
    python -m module_1.sales_csv
    python -m module_1.sales_csv "哪个地区在 3 月销售的笔记本电脑最多？"

第二个提供商来自 STRANDS_MODEL_ALT（例如 openai/gpt-5.6-luna）。
如果未设置该变量，脚本只使用 STRANDS_MODEL 运行。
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
    """汇总 2026 年销售额（数量 × 价格），按某个字段分组。

    用于回答任何关于销售额、排名或地区、产品、月份之间比较的问题。
    返回按总额从高到低排列的各组总额。

    Args:
        group_by: 分组字段。
        month: 筛选 2026 年的某个月份，范围为 1 到 6。省略则表示整个半年度。
        product: 筛选产品：Notebook、Monitor、Keyboard、Mouse 或 Headset。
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
    """无论使用哪个模型，智能体都返回的固定答案。"""

    response_data: str = Field(description="用一句中文回答。")
    main_value: float | None = Field(description="回答问题的数字，单位为巴西雷亚尔。")
    cited_groups: list[str] = Field(description="答案中提到的地区、产品或月份。")


def ask(spec: str, question: str):
    agent = Agent(
        model=build_model(spec),
        system_prompt="你负责分析销售数据。回答前请先使用工具；绝不要编造数字。",
        tools=[summarize_sales],
        callback_handler=None,  # 终端中不使用流式输出：只显示最终结果
    )
    with Stopwatch() as c:
        outcome = agent(question, structured_output_model=SalesResponse)
    return outcome, c.seconds


if __name__ == "__main__":
    question = sys.argv[1] if len(sys.argv) > 1 else "哪个地区在本半年度的销售额最高，销售额是多少？"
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
