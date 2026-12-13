"""Module 10, lab: a cost, latency, and error dashboard from traces.

Reads the spans recorded by telemetry_data.py (one JSON object per line) and generates output_data/dashboard.html:
one row per request (invoke_agent span), with session, duration, model calls,
tools, tokens, tokens read from the cache, and cost. At the top, the totals, the
p50 and p95 latency, and the budget alert: red when the period's cost exceeds the limit.

It is the same thing a dashboard in Grafana, Langfuse, or CloudWatch would do with these spans
via OTLP. Here it is a file, so it can run without any service.

    python -m module_10.dashboard                       # output_data/spans_app.jsonl
    python -m module_10.dashboard output_data/spans_demo.jsonl --budget 0.01
"""

from __future__ import annotations

import argparse
import html
import json
import statistics
import time
from collections import defaultdict
from pathlib import Path

from module_10.agent import INPUT_PRICE, OUTPUT_PRICE, cost_usd

HERE = Path(__file__).resolve().parent


def requests(file: Path) -> list[dict]:
    spans = [json.loads(l) for l in file.read_text(encoding="utf-8").splitlines() if l.strip()]
    by_trace: dict[str, list] = defaultdict(list)
    for s in spans:
        by_trace[s["trace_id"]].append(s)
    lines = []
    for trace, ss in by_trace.items():
        root = next((s for s in ss if s["name"].startswith("invoke_agent")), None)
        if root is None:
            continue
        a = root["object_attributes"]
        chats = [s for s in ss if s["name"] == "chat"]
        tools = [s for s in ss if s["name"].startswith("execute_tool")]
        errors = [s for s in ss if s["status"] == "ERROR" or s["object_attributes"].get("gen_ai.tool.status") == "error"]
        user_input, output_data = a.get("gen_ai.usage.input_tokens", 0), a.get("gen_ai.usage.output_tokens", 0)
        lines.append({
            "when": root["starting_point"], "trace": trace[:8], "session": a.get("session.id", "-"),
            "seconds": root["end"] - root["starting_point"], "calls": len(chats),
            "tools": [f["object_attributes"].get("gen_ai.tool.name") for f in tools],
            "user_input": user_input, "output_data": output_data, "cache": a.get("gen_ai.usage.cache_read_input_tokens", 0),
            "cost": cost_usd(user_input, output_data), "errors": len(errors),
            "model_slower": max((c["end"] - c["starting_point"] for c in chats), default=0),
        })
    return sorted(lines, key=lambda l: l["when"])


def thousands(n: int) -> str:
    return f"{n:,}"


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(p * (len(ordered) - 1)))]


def generate(lines: list[dict], budget: float, destination: Path) -> dict:
    durations = [l["seconds"] for l in lines]
    total = {"requests": len(lines), "cost": sum(l["cost"] for l in lines),
             "user_input": sum(l["user_input"] for l in lines), "output_data": sum(l["output_data"] for l in lines),
             "cache": sum(l["cache"] for l in lines), "errors": sum(l["errors"] for l in lines),
             "p50": statistics.median(durations) if durations else 0, "p95": percentile(durations, 0.95)}
    limit_exceeded = total["cost"] > budget
    cards = [
        ("Requests", f"{total['requests']}"),
        ("Cost", f"US$ {total['cost']:.4f}"),
        ("Budget", f"US$ {budget:.4f}"),
        ("p50 latency", f"{total['p50']:.1f} s"),
        ("p95 latency", f"{total['p95']:.1f} s"),
        ("Input tokens", thousands(total["user_input"])),
        ("Read from cache", f"{total['cache'] / max(total['user_input'], 1):.0%}"),
        ("Spans with errors", f"{total['errors']}"),
    ]
    largest = max((l["cost"] for l in lines), default=1) or 1
    message_body = "".join(
        f"<tr><td>{time.strftime('%H:%M:%S', time.localtime(l['when']))}</td><td>{html.escape(l['session'])}</td>"
        f"<td class=n>{l['seconds']:.1f} s</td><td class=n>{l['calls']}</td>"
        f"<td>{html.escape(', '.join(l['tools']) or '-')}</td>"
        f"<td class=n>{thousands(l['user_input'])}</td><td class=n>{thousands(l['output_data'])}</td><td class=n>{thousands(l['cache'])}</td>"
        f"<td class=n><span class=bar style='width:{l['cost'] / largest * 6:.2f}em'></span> {l['cost']:.4f}</td>"
        f"<td class=n>{l['errors'] or ''}</td></tr>"
        for l in lines)
    alert = (f"<p class='alert'>Budget exceeded: US$ {total['cost']:.4f} spent, limit of "
              f"US$ {budget:.4f}.</p>" if limit_exceeded else
              f"<p class='ok'>Within budget: {total['cost'] / budget:.0%} of US$ {budget:.4f}.</p>")
    destination.write_text(f"""<!DOCTYPE html><html lang="en-US"><head><meta charset="utf-8">
<title>Support agent dashboard</title><style>
body{{font:15px/1.4 system-ui,sans-serif;margin:2rem;color:#1d2430;background:#f6f7f9}}
h1{{font-size:1.4rem;margin:0 0 .3rem}} .sub{{color:#5b6472;margin:0 0 1.2rem}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(9rem,1fr));gap:.6rem;margin-bottom:1rem}}
.card{{background:#fff;border:1px solid #dde1e7;border-radius:6px;padding:.6rem .8rem}}
.card b{{display:block;font-size:1.25rem;font-variant-numeric:tabular-nums}} .card span{{color:#5b6472;font-size:.8rem}}
.alert{{background:#fde8e8;border-left:4px solid #c81e1e;padding:.6rem .8rem}} .ok{{background:#e6f4ea;border-left:4px solid #1e7b34;padding:.6rem .8rem}}
table{{border-collapse:collapse;width:100%;background:#fff;font-size:.85rem}} th,td{{border-bottom:1px solid #e5e8ec;padding:.35rem .5rem;text-align:left}}
th{{background:#eef0f3}} .n{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}}
.bar{{display:inline-block;height:.6em;background:#3b6fd8;border-radius:2px;vertical-align:middle}}
</style></head><body>
<h1>Support agent: cost, latency, and errors</h1>
<p class="sub">{len(lines)} requests read from OpenTelemetry spans. Example prices: US$ {INPUT_PRICE:.2f} per million input tokens and US$ {OUTPUT_PRICE:.2f} per million output tokens.</p>
<div class="cards">{''.join(f'<div class=card><span>{r}</span><b>{v}</b></div>' for r, v in cards)}</div>
{alert}
<table><thead><tr><th>Time</th><th>Session</th><th>Duration</th><th>Calls</th><th>Tools</th><th>Input</th><th>Output</th><th>Cache</th><th>Cost US$</th><th>Errors</th></tr></thead>
<tbody>{message_body}</tbody></table></body></html>""", encoding="utf-8")
    return {**total, "limit_exceeded": limit_exceeded}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("file", nargs="?", default=str(HERE / "output_data" / "spans_app.jsonl"))
    p.add_argument("--budget", type=float, default=0.02, help="cost limit for the period, in US$")
    args = p.parse_args()
    destination = HERE / "output_data" / "dashboard.html"
    total = generate(requests(Path(args.file)), args.budget, destination)
    print(f"{total['requests']} requests, US$ {total['cost']:.4f}, p50 {total['p50']:.1f} s, "
          f"p95 {total['p95']:.1f} s, {total['cache'] / max(total['user_input'], 1):.0%} of input read from cache, "
          f"{total['errors']} spans with errors -> {destination}")
    if total["limit_exceeded"]:
        print(f"ALERT: US$ {args.budget:.4f} budget exceeded")
        raise SystemExit(1)  # so a scheduler or CI job can treat it as a failure
