"""Module 4: incident INC-4127 and the tools for investigating it.

The data in data/ simulates a store's observability: alert, runbook, logs, per-minute metrics, and the list of deploys. The two lab patterns (agents as tools and Graph) use the same tools and the same expert prompts, so the comparison is fair.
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
    "Investigate incident INC-4127. State the severity according to the runbook, the root cause with the evidence "
    "(times, versions, messages), and the first recommended action."
)


@tool
def read_alert() -> str:
    """Reads the alert for incident INC-4127: symptom, start time, and services involved."""
    return (RECORDS / "alert.md").read_text(encoding="utf-8")


@tool
def runbook_read() -> str:
    """Reads the checkout error runbook: severity criteria and first steps."""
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
    """Searches the logs from 2026-12-09, from 13:00 to 14:45, and returns counts and examples.

    The return value includes the total found, the count by service and by message (most
    frequent first), and up to `limit` example lines. Start with the counts.

    Args:
        service: Filters by service.
        severity_level: Filters by log level.
        since: Inclusive start time, such as "14:00" or "2026-12-09T14:00".
        until: Inclusive end time, in the same format.
        text: Text that the message must contain, case-insensitive.
        limit: Number of example lines to return, from 0 to 50.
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
    """Summarizes a service's per-minute metrics: minimum, maximum, average, and when the value changed levels.

    Available metrics: error_rate_pct, latency_p95_ms, connections_db_in_use, requests_per_minute, cpu_pct.
    Not every service has all of them. Without `metric`, summarizes all metrics for the service.

    Args:
        service: Service to query.
        metric: A single metric, such as "error_rate_pct".
        since: Start time, such as "13:30".
        until: End time, such as "14:30".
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
        raise ValueError(f"Nothing found. Metrics for {service}: {', '.join(existing)}.")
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
    """Lists recent deploys with the time, version, author, and summary of the changes.

    Args:
        since: Only deploys from this time on 2026-12-09, such as "12:00".
        service: Only deploys for this service.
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
    """Minutes when the value jumped (3 times or more) relative to the average of the previous 5 minutes
    and remained at the new level for the next 2 minutes."""

    def jumped(before: float, value: float) -> bool:
        return abs(value - before) > 1 and (value >= 3 * before or value <= before / 3)

    marcos = []
    for i in range(5, len(series) - 2):
        before = sum(v for _, v in series[i - 5 : i]) / 5
        if all(jumped(before, series[j][1]) for j in (i, i + 1, i + 2)):
            if not marcos or marcos[-1][0] < i - 5:
                after = sum(v for _, v in series[i : i + 3]) / 3
                marcos.append((i, f"{series[i][0]}: de ~{before:.0f} para ~{after:.0f}"))
    return [text for _, text in marcos]


def verify(text: str) -> dict:
    """Checks the answer against the actual cause: the payments v2.31.0 deploy reduced the connection pool to 5."""
    t = text.lower()
    return {
        "version": "2.31.0" in t,
        "pool": "pool" in t,
        "rollback": any(p in t for p in ("rollback", "roll back", "revert", "2.30.4")),
        "sev2": "sev2" in t.replace("-", "").replace(" ", ""),
    }


def accuracy(text: str) -> str:
    items = verify(text)
    return f"{sum(items.values())}/{len(items)} ({', '.join(k for k, v in items.items() if v) or 'none'})"


SPECIALISTS = {
    "log_analyst": (
        "You analyze production logs. Find the errors that started together with the symptom, "
        "the originating service, and the exact message. Separate cause from consequence. Respond in up to 8 lines.",
        [logs_search],
    ),
    "metrics_analyst": (
        "You analyze production metrics. Find what changed levels near the start of the symptom "
        "and at what minute. Ignore anything that changed at another time. Respond in up to 8 lines.",
        [metrics_query],
    ),
    "change_analyst": (
        "You analyze recent production changes. Find the deploys that coincide with the start of the "
        "symptom and what configuration each one changed. Respond in up to 8 lines.",
        [list_deploys],
    ),
}
