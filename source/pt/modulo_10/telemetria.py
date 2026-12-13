"""Módulo 10: traces do agente com OpenTelemetry.

O Strands emite spans no padrão GenAI do OpenTelemetry:

    invoke_agent suporte                 a requisição inteira, com o total de tokens
      execute_event_loop_cycle           um turno do laço
        chat                             uma chamada ao modelo: tokens, modelo, duração
        execute_tool consultar_frete     uma ferramenta: nome, id da chamada, status

ligar_telemetria() manda esses spans para um arquivo JSONL (o painel.py lê dele) e,
se OTEL_EXPORTER_OTLP_ENDPOINT estiver definido, também para um coletor OTLP:
Jaeger, Grafana Tempo, Langfuse, CloudWatch pelo ADOT, ou o que o seu time usa.

O exportador para arquivo guarda só os atributos dos spans. Os eventos, que trazem
o prompt, as mensagens e o resultado de cada ferramenta (dados de cliente, inclusive),
ficam de fora, a não ser que você peça com com_mensagens=True.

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

SAIDA = Path(__file__).resolve().parent / "saida"


class ArquivoDeSpans(SpanExporter):
    """Grava cada span terminado como uma linha JSON."""

    def __init__(self, caminho: Path, com_mensagens: bool = False):
        self.caminho = caminho
        self.com_mensagens = com_mensagens
        self._trava = threading.Lock()
        caminho.parent.mkdir(parents=True, exist_ok=True)

    def export(self, spans: list[ReadableSpan]) -> SpanExportResult:
        with self._trava, self.caminho.open("a", encoding="utf-8") as f:
            for s in spans:
                linha = {
                    "nome": s.name,
                    "trace_id": f"{s.context.trace_id:032x}",
                    "span_id": f"{s.context.span_id:016x}",
                    "pai": f"{s.parent.span_id:016x}" if s.parent else None,
                    "inicio": s.start_time / 1e9,
                    "fim": s.end_time / 1e9,
                    "status": s.status.status_code.name,
                    "atributos": {k: v if isinstance(v, (str, int, float, bool)) else list(v)
                                  for k, v in s.attributes.items()},
                }
                if self.com_mensagens:
                    linha["eventos"] = [{"nome": e.name, **dict(e.attributes)} for e in s.events]
                f.write(json.dumps(linha, ensure_ascii=False) + "\n")
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        pass


def ligar_telemetria(arquivo: Path = SAIDA / "spans.jsonl", com_mensagens: bool = False) -> StrandsTelemetry:
    telemetria = StrandsTelemetry()
    telemetria.tracer_provider.add_span_processor(SimpleSpanProcessor(ArquivoDeSpans(arquivo, com_mensagens)))
    if os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        telemetria.setup_otlp_exporter()  # lê endpoint e headers das variáveis OTEL_* padrão
    return telemetria


def arvore(arquivo: Path, trace_id: str) -> str:
    """Desenha os spans de um trace como árvore, com duração, tokens e status."""
    spans = [json.loads(linha) for linha in arquivo.read_text(encoding="utf-8").splitlines()]
    spans = [s for s in spans if s["trace_id"] == trace_id]
    filhos: dict[str | None, list] = {}
    for s in sorted(spans, key=lambda s: s["inicio"]):
        filhos.setdefault(s["pai"], []).append(s)
    linhas: list[str] = []

    def desenhar(span: dict, nivel: int) -> None:
        a = span["atributos"]
        extra = ""
        if "gen_ai.usage.input_tokens" in a:
            extra = f"  entrada={a['gen_ai.usage.input_tokens']} saída={a['gen_ai.usage.output_tokens']}"
        if span["status"] == "ERROR" or a.get("gen_ai.tool.status") == "error":
            extra += "  ERRO"
        linhas.append(f"{'  ' * nivel}{span['nome']:<{40 - 2 * nivel}} {span['fim'] - span['inicio']:6.2f} s{extra}")
        for filho in filhos.get(span["span_id"], []):
            desenhar(filho, nivel + 1)

    ids = {s["span_id"] for s in spans}
    for raiz in [s for s in spans if s["pai"] not in ids]:
        desenhar(raiz, 0)
    return "\n".join(linhas)


if __name__ == "__main__":
    from modulo_10.agente import criar_agente, uso

    arquivo = SAIDA / "spans_demo.jsonl"
    arquivo.unlink(missing_ok=True)
    ligar_telemetria(arquivo)
    for pergunta in ["Quando chega o meu pedido PED-1002?", "Pode reagendar a entrega do PED-1004 para 20/12?"]:
        agente = criar_agente(trace_attributes={"session.id": "demo", "loja.canal": "chat"})
        resultado = agente(pergunta)
        print(f"\n> {pergunta}\n{str(resultado).strip()}\n{uso(resultado)}")
        ultimo = json.loads(arquivo.read_text(encoding="utf-8").splitlines()[-1])
        print(arvore(arquivo, ultimo["trace_id"]))
