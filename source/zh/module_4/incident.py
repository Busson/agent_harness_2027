"""模块 4：事件 INC-4127 及用于调查它的工具。

data/ 中的数据模拟了一家商店的可观测性数据：告警、runbook、日志、按分钟记录的指标以及部署列表。实验中的两种模式（智能体作为工具和 Graph）使用相同的工具和专家提示词，以确保比较公平。
"""

import csv
import json
import re
from collections import Counter
from pathlib import Path
from typing import Literal

from strands import tool

RECORDS = Path(__file__).resolve().parent / "data"
LOGS = [json.loads(line) for line in (RECORDS / "logs.jsonl").read_text(encoding="utf-8").splitlines()]
with (RECORDS / "metrics.csv").open(encoding="utf-8") as f:
    METRICS = list(csv.DictReader(f))
DEPLOYS = json.loads((RECORDS / "deploys.json").read_text(encoding="utf-8"))
SERVICES = Literal["checkout", "payments", "inventory", "catalog", "search", "cdn", "database"]

TASK = (
    "调查事件 INC-4127。根据 runbook 说明严重性，并结合证据（时间、版本、消息）给出根因和建议的第一项操作。"
)


@tool
def read_alert() -> str:
    """读取事件 INC-4127 的告警：症状、开始时间和涉及的服务。"""
    return (RECORDS / "alert.md").read_text(encoding="utf-8")


@tool
def runbook_read() -> str:
    """读取 checkout 错误的 runbook：严重性标准和第一步操作。"""
    return (RECORDS / "runbook.md").read_text(encoding="utf-8")


@tool
def logs_search(
    service: SERVICES | None = None,
    severity_level: Literal["INFO", "WARN", "ERROR"] | None = None,
    since: str | None = None,
    until: str | None = None,
    text: str | None = None,
    limit: int = 20,
) -> dict:
    """搜索 2026-12-09 13:00 至 14:45 的日志，并返回计数和示例。

    返回结果包括找到的总数、按服务和消息统计的数量（按出现频率降序排列），以及最多 `limit` 行示例。请先查看计数。

    Args:
        service: 按服务筛选。
        severity_level: 按日志级别筛选。
        since: 起始时间（包括该时间），格式为 "14:00" 或 "2026-12-09T14:00"。
        until: 结束时间（包括该时间），使用相同格式。
        text: 消息必须包含的片段，不区分大小写。
        limit: 返回的示例行数，范围为 0 到 50。
    """
    findings = [
        line
        for line in LOGS
        if (not service or line["service"] == service)
        and (not severity_level or line["severity_level"] == severity_level)
        and (not since or line["ts"] >= _time(since))
        and (not until or line["ts"] <= _time(until) + ":59")
        and (not text or text.lower() in line["message"].lower())
    ]
    messages = Counter(f"{l['service']} {l['severity_level']}: {_without_numbers(l['message'])}" for l in findings)
    return {
        "found_items": len(findings),
        "per_service": dict(Counter(l["service"] for l in findings).most_common()),
        "most_frequent_messages": dict(messages.most_common(8)),
        "first": findings[0] if findings else None,
        "examples": findings[: max(0, min(limit, 50))],
    }


@tool
def metrics_query(service: SERVICES, metric: str | None = None, since: str | None = None, until: str | None = None) -> dict:
    """汇总某项服务的分钟级指标：最小值、最大值、平均值，以及数值发生层级变化的时间。

    现有指标：error_rate_pct、latency_p95_ms、connections_db_in_use、requests_per_minute、cpu_pct。
    并非每项服务都有全部指标。不指定 `metric` 时，汇总该服务的所有指标。

    Args:
        service: 要查询的服务。
        metric: 单个指标，例如 "error_rate_pct"。
        since: 起始时间，例如 "13:30"。
        until: 结束时间，例如 "14:30"。
    """
    lines = [
        m
        for m in METRICS
        if m["service"] == service
        and (not metric or m["metric"] == metric)
        and (not since or m["minute"] >= _time(since))
        and (not until or m["minute"] <= _time(until))
    ]
    if not lines:
        existing = sorted({m["metric"] for m in METRICS if m["service"] == service})
        raise ValueError(f"未找到任何内容。{service} 的指标：{', '.join(existing)}。")
    summary = {}
    for name in sorted({m["metric"] for m in lines}):
        series = [(m["minute"][11:16], float(m["value"])) for m in lines if m["metric"] == name]
        values = [v for _, v in series]
        summary[name] = {
            "minimum": min(values),
            "maximum": max(values),
            "average": round(sum(values) / len(values), 2),
            "level_changes": _changes(series),
        }
    return {"service": service, "metrics": summary}


@tool
def list_deploys(since: str | None = None, service: SERVICES | None = None) -> list[dict]:
    """列出最近的部署，包括时间、版本、作者和变更摘要。

    Args:
        since: 仅列出从 2026-12-09 此时间开始的部署，例如 "12:00"。
        service: 仅列出此服务的部署。
    """
    return [
        d
        for d in DEPLOYS
        if (not since or d["starting_point"] >= _time(since)) and (not service or d["service"] == service)
    ]


def _time(text: str) -> str:
    text = text.strip()
    return text[:16] if "T" in text else f"2026-12-09T{text[:5]}"


def _without_numbers(message: str) -> str:
    return re.sub(r"\d+(\.\d+)?", "N", message)


def _changes(series: list[tuple[str, float]]) -> list[str]:
    """返回相对于前 5 分钟平均值跳变（3 倍或以上），且在接下来 2 分钟保持新水平的分钟。"""

    def jumped(before: float, value: float) -> bool:
        return abs(value - before) > 1 and (value >= 3 * before or value <= before / 3)

    marcos = []
    for i in range(5, len(series) - 2):
        before = sum(v for _, v in series[i - 5 : i]) / 5
        if all(jumped(before, series[j][1]) for j in (i, i + 1, i + 2)):
            if not marcos or marcos[-1][0] < i - 5:
                after = sum(v for _, v in series[i : i + 3]) / 3
                marcos.append((i, f"{series[i][0]}: 从约 {before:.0f} 变为约 {after:.0f}"))
    return [text for _, text in marcos]


def verify(text: str) -> dict:
    """根据真实原因核对回答：payments 部署 v2.31.0 将连接池减少到了 5。"""
    t = text.lower()
    return {
        "version": "2.31.0" in t,
        "pool": "pool" in t or "连接池" in t,
        "rollback": any(p in t for p in ("rollback", "回滚", "回退", "2.30.4")),
        "sev2": "sev2" in t.replace("-", "").replace(" ", ""),
    }


def accuracy(text: str) -> str:
    items = verify(text)
    return f"{sum(items.values())}/{len(items)} ({', '.join(k for k, v in items.items() if v) or '无'})"


SPECIALISTS = {
    "log_analyst": (
        "你负责分析生产日志。找出与症状同时开始的错误、源服务和确切消息。区分原因与后果。请在 8 行以内回答。",
        [logs_search],
    ),
    "metrics_analyst": (
        "你负责分析生产指标。找出症状开始附近发生层级变化的指标，以及变化发生的分钟。忽略其他时间发生的变化。请在 8 行以内回答。",
        [metrics_query],
    ),
    "change_analyst": (
        "你负责分析生产环境中的近期变更。找出与症状开始时间相符的部署，以及每个部署对配置做了哪些修改。请在 8 行以内回答。",
        [list_deploys],
    ),
}
