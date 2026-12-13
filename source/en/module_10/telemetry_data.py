"""Module 10: agent traces with OpenTelemetry.

Strands emits spans following the OpenTelemetry GenAI standard:

    invoke_agent support                 the entire request, with the total token count
      execute_event_loop_cycle           one agent-loop turn
        chat                             a model call: tokens, model, duration
        execute_tool consult_freight     a tool: name, call ID, status

enable_telemetry() sends these spans to a JSONL file (dashboard.py reads it) and,
if OTEL_EXPORTER_OTLP_ENDPOINT is set, also to an OTLP collector:
Jaeger, Grafana Tempo, Langfuse, CloudWatch through ADOT, or whatever your team uses.

The file exporter stores only the span attributes. The events, which contain
the prompt, messages, and result of each tool (including customer data),
are omitted unless you request them with with_messages=True.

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
    """Writes each completed span as a JSON line."""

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
        telemetry_data.setup_otlp_exporter()  # reads the endpoint and headers from the standard OTEL_* variables
    return telemetry_data


def tree(file: Path, trace_id: str) -> str:
    """Draws the spans of a trace as a tree, with duration, tokens, and status."""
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
            extra = f"  input={a['gen_ai.usage.input_tokens']} output={a['gen_ai.usage.output_tokens']}"
        if span["status"] == "ERROR" or a.get("gen_ai.tool.status") == "error":
            extra += "  ERROR"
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
    for question in ["When will my order ORDER-1002 arrive?", "Can you reschedule the delivery of ORDER-1004 for 20/12?"]:
        agent = create_agent(trace_attributes={"session.id": "demo", "store.channel": "chat"})
        outcome = agent(question)
        print(f"\n> {question}\n{str(outcome).strip()}\n{usage_mode(outcome)}")
        last = json.loads(file.read_text(encoding="utf-8").splitlines()[-1])
        print(tree(file, last["trace_id"]))
