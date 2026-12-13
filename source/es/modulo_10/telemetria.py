"""Módulo 10: traces del agente con OpenTelemetry.

Strands emite spans según el estándar GenAI de OpenTelemetry:

    invoke_agent soporte                 la solicitud completa, con el total de tokens
      execute_event_loop_cycle           un turno del bucle
        chat                             una llamada al modelo: tokens, modelo, duración
        execute_tool consultar_flete     una herramienta: nombre, id de la llamada, estado

activar_telemetria() envía estos spans a un archivo JSONL (panel.py lo lee) y,
si OTEL_EXPORTER_OTLP_ENDPOINT está definido, también a un colector OTLP:
Jaeger, Grafana Tempo, Langfuse, CloudWatch mediante ADOT o lo que use tu equipo.

El exportador de archivo guarda solo los atributos de los spans. Los eventos, que contienen
el prompt, los mensajes y el resultado de cada herramienta (incluidos los datos del cliente),
se omiten, a menos que lo solicites con con_mensajes=True.

    python -m modulo_10.telemetria
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
from strands.telemetry import StrandsTelemetry

SALIDA = Path(__file__).resolve().parent / "salida"


class ArchivoDeSpans(SpanExporter):
    """Guarda cada span terminado como una línea JSON."""

    def __init__(self, camino: Path, con_mensajes: bool = False):
        self.camino = camino
        self.con_mensajes = con_mensajes
        self._bloqueo = threading.Lock()
        camino.parent.mkdir(parents=True, exist_ok=True)

    def export(self, spans: list[ReadableSpan]) -> SpanExportResult:
        with self._bloqueo, self.camino.open("a", encoding="utf-8") as f:
            for s in spans:
                linea = {
                    "nombre": s.name,
                    "trace_id": f"{s.context.trace_id:032x}",
                    "span_id": f"{s.context.span_id:016x}",
                    "padre": f"{s.parent.span_id:016x}" if s.parent else None,
                    "inicio": s.start_time / 1e9,
                    "fin": s.end_time / 1e9,
                    "status": s.status.status_code.name,
                    "atributos": {k: v if isinstance(v, (str, int, float, bool)) else list(v)
                                  for k, v in s.attributes.items()},
                }
                if self.con_mensajes:
                    linea["eventos"] = [{"nombre": e.name, **dict(e.attributes)} for e in s.events]
                f.write(json.dumps(linea, ensure_ascii=False) + "\n")
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        pass


def activar_telemetria(archivo: Path = SALIDA / "spans.jsonl", con_mensajes: bool = False) -> StrandsTelemetry:
    telemetria = StrandsTelemetry()
    telemetria.tracer_provider.add_span_processor(SimpleSpanProcessor(ArchivoDeSpans(archivo, con_mensajes)))
    if os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        telemetria.setup_otlp_exporter()  # lee el endpoint y los headers de las variables OTEL_* estándar
    return telemetria


def arbol(archivo: Path, trace_id: str) -> str:
    """Dibuja los spans de un trace como un árbol, con duración, tokens y estado."""
    spans = [json.loads(linea) for linea in archivo.read_text(encoding="utf-8").splitlines()]
    spans = [s for s in spans if s["trace_id"] == trace_id]
    hijos: dict[str | None, list] = {}
    for s in sorted(spans, key=lambda s: s["inicio"]):
        hijos.setdefault(s["padre"], []).append(s)
    lineas: list[str] = []

    def dibujar(span: dict, nivel: int) -> None:
        a = span["atributos"]
        extra = ""
        if "gen_ai.usage.input_tokens" in a:
            extra = f"  entrada={a['gen_ai.usage.input_tokens']} saída={a['gen_ai.usage.output_tokens']}"
        if span["status"] == "ERROR" or a.get("gen_ai.tool.status") == "error":
            extra += "  ERROR"
        lineas.append(f"{'  ' * nivel}{span['nombre']:<{40 - 2 * nivel}} {span['fin'] - span['inicio']:6.2f} s{extra}")
        for hijo in hijos.get(span["span_id"], []):
            dibujar(hijo, nivel + 1)

    ids = {s["span_id"] for s in spans}
    for raiz in [s for s in spans if s["padre"] not in ids]:
        dibujar(raiz, 0)
    return "\n".join(lineas)


if __name__ == "__main__":
    from modulo_10.agente import crear_agente, uso

    archivo = SALIDA / "spans_demo.jsonl"
    archivo.unlink(missing_ok=True)
    activar_telemetria(archivo)
    for pregunta in ["¿Cuándo llega mi pedido PED-1002?", "¿Puedes reprogramar la entrega del PED-1004 para 20/12?"]:
        agente = crear_agente(trace_attributes={"session.id": "demo", "tienda.canal": "chat"})
        resultado = agente(pregunta)
        print(f"\n> {pregunta}\n{str(resultado).strip()}\n{uso(resultado)}")
        ultimo = json.loads(archivo.read_text(encoding="utf-8").splitlines()[-1])
        print(arbol(archivo, ultimo["trace_id"]))
