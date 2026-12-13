"""模块 10：使用 OpenTelemetry 记录智能体的 trace。

Strands 会以 OpenTelemetry 的 GenAI 标准发出 span：

    invoke_agent 支持                 整个请求，包含 token 总数
      execute_event_loop_cycle       智能体循环的一轮
        chat                         一次模型调用：token、模型、耗时
        execute_tool consult_freight 一个工具：名称、调用 ID、状态

enable_telemetry() 会将这些 span 写入 JSONL 文件（dashboard.py 会读取该文件），
如果设置了 OTEL_EXPORTER_OTLP_ENDPOINT，也会将它们发送到 OTLP 收集器：
Jaeger、Grafana Tempo、Langfuse、通过 ADOT 的 CloudWatch，或团队使用的其他工具。

文件导出器只保存 span 的属性。包含提示词、消息和每个工具结果的事件（包括客户数据）
不会被保存，除非使用 with_messages=True。

    python -m module_10.telemetry_data
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
from strands.telemetry import StrandsTelemetry

OUTPUT = Path(__file__).resolve().parent / "output_data"


class SpanFile(SpanExporter):
    """将每个已完成的 span 写入一行 JSON。"""

    def __init__(self, file_path: Path, with_messages: bool = False):
        self.file_path = file_path
        self.with_messages = with_messages
        self._lock = threading.Lock()
        file_path.parent.mkdir(parents=True, exist_ok=True)

    def export(self, spans: list[ReadableSpan]) -> SpanExportResult:
        with self._lock, self.file_path.open("a", encoding="utf-8") as f:
            for s in spans:
                line = {
                    "name": s.name,
                    "trace_id": f"{s.context.trace_id:032x}",
                    "span_id": f"{s.context.span_id:016x}",
                    "parent_node": f"{s.parent.span_id:016x}" if s.parent else None,
                    "starting_point": s.start_time / 1e9,
                    "end": s.end_time / 1e9,
                    "status": s.status.status_code.name,
                    "object_attributes": {k: v if isinstance(v, (str, int, float, bool)) else list(v)
                                  for k, v in s.attributes.items()},
                }
                if self.with_messages:
                    line["recorded_events"] = [{"name": e.name, **dict(e.attributes)} for e in s.events]
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        pass


def enable_telemetry(file: Path = OUTPUT / "spans.jsonl", with_messages: bool = False) -> StrandsTelemetry:
    telemetry_data = StrandsTelemetry()
    telemetry_data.tracer_provider.add_span_processor(SimpleSpanProcessor(SpanFile(file, with_messages)))
    if os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        telemetry_data.setup_otlp_exporter()  # 从标准 OTEL_* 变量读取 endpoint 和 headers
    return telemetry_data


def tree(file: Path, trace_id: str) -> str:
    """将 trace 的 span 以树形结构绘制出来，并显示耗时、token 和状态。"""
    spans = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]
    spans = [s for s in spans if s["trace_id"] == trace_id]
    children: dict[str | None, list] = {}
    for s in sorted(spans, key=lambda s: s["starting_point"]):
        children.setdefault(s["parent_node"], []).append(s)
    lines: list[str] = []

    def draw(span: dict, severity_level: int) -> None:
        a = span["object_attributes"]
        extra = ""
        if "gen_ai.usage.input_tokens" in a:
            extra = f"  输入={a['gen_ai.usage.input_tokens']} 输出={a['gen_ai.usage.output_tokens']}"
        if span["status"] == "ERROR" or a.get("gen_ai.tool.status") == "error":
            extra += "  错误"
        lines.append(f"{'  ' * severity_level}{span['name']:<{40 - 2 * severity_level}} {span['end'] - span['starting_point']:6.2f} s{extra}")
        for child in children.get(span["span_id"], []):
            draw(child, severity_level + 1)

    ids = {s["span_id"] for s in spans}
    for root in [s for s in spans if s["parent_node"] not in ids]:
        draw(root, 0)
    return "\n".join(lines)


if __name__ == "__main__":
    from module_10.agent import create_agent, usage_mode

    file = OUTPUT / "spans_demo.jsonl"
    file.unlink(missing_ok=True)
    enable_telemetry(file)
    for question in ["我的订单 ORDER-1002 什么时候送达？", "可以将 ORDER-1004 的配送改到 20/12 吗？"]:
        agent = create_agent(trace_attributes={"session.id": "demo", "store.channel": "chat"})
        outcome = agent(question)
        print(f"\n> {question}\n{str(outcome).strip()}\n{usage_mode(outcome)}")
        last = json.loads(file.read_text(encoding="utf-8").splitlines()[-1])
        print(tree(file, last["trace_id"]))
