"""模块 10，实验：根据 trace 生成成本、延迟和错误面板。

读取 telemetry_data.py 记录的 spans（每行一个 JSON），并生成 output_data/dashboard.html：
每个请求（span invoke_agent）一行，包含会话、耗时、模型调用次数、工具、
token、从缓存读取的 token 和成本。顶部显示总计、p50 和 p95 延迟，以及预算
告警：当期间成本超过限额时显示红色。

这与 Grafana、Langfuse 或 CloudWatch 通过 OTLP 使用这些 spans 生成的面板相同。
这里只生成一个文件，因此无需运行任何服务。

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
        ("请求数", f"{total['requests']}"),
        ("成本", f"US$ {total['cost']:.4f}"),
        ("预算", f"US$ {budget:.4f}"),
        ("p50 延迟", f"{total['p50']:.1f} s"),
        ("p95 延迟", f"{total['p95']:.1f} s"),
        ("输入 token", thousands(total["user_input"])),
        ("从缓存读取", f"{total['cache'] / max(total['user_input'], 1):.0%}"),
        ("错误 spans", f"{total['errors']}"),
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
    alert = (f"<p class='alert'>预算超支：已支出 US$ {total['cost']:.4f}，限额为 "
              f"US$ {budget:.4f}。</p>" if limit_exceeded else
              f"<p class='ok'>未超出预算：已使用 US$ {budget:.4f} 的 {total['cost'] / budget:.0%}。</p>")
    destination.write_text(f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>支持智能体面板</title><style>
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
<h1>支持智能体：成本、延迟和错误</h1>
<p class="sub">{len(lines)} 个请求读取自 OpenTelemetry spans。示例价格：输入 token 每百万 US$ {INPUT_PRICE:.2f}，输出 token 每百万 US$ {OUTPUT_PRICE:.2f}。</p>
<div class="cards">{''.join(f'<div class=card><span>{r}</span><b>{v}</b></div>' for r, v in cards)}</div>
{alert}
<table><thead><tr><th>时间</th><th>会话</th><th>时长</th><th>调用次数</th><th>工具</th><th>输入</th><th>输出</th><th>缓存</th><th>成本 US$</th><th>错误</th></tr></thead>
<tbody>{message_body}</tbody></table></body></html>""", encoding="utf-8")
    return {**total, "limit_exceeded": limit_exceeded}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("file", nargs="?", default=str(HERE / "output_data" / "spans_app.jsonl"))
    p.add_argument("--budget", type=float, default=0.02, help="期间成本限额，单位为 US$")
    args = p.parse_args()
    destination = HERE / "output_data" / "dashboard.html"
    total = generate(requests(Path(args.file)), args.budget, destination)
    print(f"{total['requests']} 个请求，US$ {total['cost']:.4f}，p50 {total['p50']:.1f} s，"
          f"p95 {total['p95']:.1f} s，输入的 {total['cache'] / max(total['user_input'], 1):.0%} 从缓存读取，"
          f"{total['errors']} 个错误 spans -> {destination}")
    if total["limit_exceeded"]:
        print(f"警告：预算 US$ {args.budget:.4f} 已超支")
        raise SystemExit(1)  # 让调度程序或 CI job 将其视为失败
