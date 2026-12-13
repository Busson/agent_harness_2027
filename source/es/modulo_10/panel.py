"""Módulo 10, laboratorio: un panel de costo, latencia y errores a partir de los traces.

Lee los spans registrados por telemetria.py (un JSON por línea) y genera salida/panel.html:
una fila por solicitud (span invoke_agent), con sesión, duración, llamadas al modelo,
herramientas, tokens, tokens leídos del caché y costo. En la parte superior, los totales,
la latencia p50 y p95, y la alerta de presupuesto: roja cuando el costo del período supera el límite.

Es lo mismo que haría un panel en Grafana, Langfuse o CloudWatch con estos spans
mediante OTLP. Aquí es un archivo, para ejecutarlo sin ningún servicio.

    python -m modulo_10.panel                       # salida/spans_app.jsonl
    python -m modulo_10.panel salida/spans_demo.jsonl --presupuesto 0.01
"""

from __future__ import annotations

import argparse
import html
import json
import statistics
import time
from collections import defaultdict
from pathlib import Path

from modulo_10.agente import PRECIO_ENTRADA, PRECIO_SALIDA, costo_usd

AQUI = Path(__file__).resolve().parent


def solicitudes(archivo: Path) -> list[dict]:
    spans = [json.loads(l) for l in archivo.read_text(encoding="utf-8").splitlines() if l.strip()]
    por_trace: dict[str, list] = defaultdict(list)
    for s in spans:
        por_trace[s["trace_id"]].append(s)
    lineas = []
    for trace, ss in por_trace.items():
        raiz = next((s for s in ss if s["nombre"].startswith("invoke_agent")), None)
        if raiz is None:
            continue
        a = raiz["atributos"]
        chats = [s for s in ss if s["nombre"] == "chat"]
        herramientas = [s for s in ss if s["nombre"].startswith("execute_tool")]
        errores = [s for s in ss if s["status"] == "ERROR" or s["atributos"].get("gen_ai.tool.status") == "error"]
        entrada, salida = a.get("gen_ai.usage.input_tokens", 0), a.get("gen_ai.usage.output_tokens", 0)
        lineas.append({
            "cuando": raiz["inicio"], "trace": trace[:8], "sesion": a.get("session.id", "-"),
            "segundos": raiz["fin"] - raiz["inicio"], "llamadas": len(chats),
            "herramientas": [f["atributos"].get("gen_ai.tool.name") for f in herramientas],
            "entrada": entrada, "salida": salida, "cache": a.get("gen_ai.usage.cache_read_input_tokens", 0),
            "costo": costo_usd(entrada, salida), "errores": len(errores),
            "modelo_mas_lento": max((c["fin"] - c["inicio"] for c in chats), default=0),
        })
    return sorted(lineas, key=lambda l: l["cuando"])


def miles(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def percentil(valores: list[float], p: float) -> float:
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    return ordenados[min(len(ordenados) - 1, round(p * (len(ordenados) - 1)))]


def generar(lineas: list[dict], presupuesto: float, destino: Path) -> dict:
    duraciones = [l["segundos"] for l in lineas]
    total = {"solicitudes": len(lineas), "costo": sum(l["costo"] for l in lineas),
             "entrada": sum(l["entrada"] for l in lineas), "salida": sum(l["salida"] for l in lineas),
             "cache": sum(l["cache"] for l in lineas), "errores": sum(l["errores"] for l in lineas),
             "p50": statistics.median(duraciones) if duraciones else 0, "p95": percentil(duraciones, 0.95)}
    excedio = total["costo"] > presupuesto
    tarjetas = [
        ("Solicitudes", f"{total['solicitudes']}"),
        ("Costo", f"US$ {total['costo']:.4f}"),
        ("Presupuesto", f"US$ {presupuesto:.4f}"),
        ("Latencia p50", f"{total['p50']:.1f} s"),
        ("Latencia p95", f"{total['p95']:.1f} s"),
        ("Tokens de entrada", miles(total["entrada"])),
        ("Leídos del caché", f"{total['cache'] / max(total['entrada'], 1):.0%}"),
        ("Spans con error", f"{total['errores']}"),
    ]
    mayor = max((l["costo"] for l in lineas), default=1) or 1
    cuerpo = "".join(
        f"<tr><td>{time.strftime('%H:%M:%S', time.localtime(l['cuando']))}</td><td>{html.escape(l['sesion'])}</td>"
        f"<td class=n>{l['segundos']:.1f} s</td><td class=n>{l['llamadas']}</td>"
        f"<td>{html.escape(', '.join(l['herramientas']) or '-')}</td>"
        f"<td class=n>{miles(l['entrada'])}</td><td class=n>{miles(l['salida'])}</td><td class=n>{miles(l['cache'])}</td>"
        f"<td class=n><span class=barra style='width:{l['costo'] / mayor * 6:.2f}em'></span> {l['costo']:.4f}</td>"
        f"<td class=n>{l['errores'] or ''}</td></tr>"
        for l in lineas)
    alerta = (f"<p class='alerta'>Presupuesto excedido: se gastaron US$ {total['costo']:.4f}, con un límite de "
              f"US$ {presupuesto:.4f}.</p>" if excedio else
              f"<p class='ok'>Dentro del presupuesto: {total['costo'] / presupuesto:.0%} de US$ {presupuesto:.4f}.</p>")
    destino.write_text(f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">
<title>Panel del agente de soporte</title><style>
body{{font:15px/1.4 system-ui,sans-serif;margin:2rem;color:#1d2430;background:#f6f7f9}}
h1{{font-size:1.4rem;margin:0 0 .3rem}} .sub{{color:#5b6472;margin:0 0 1.2rem}}
.tarjetas{{display:grid;grid-template-columns:repeat(auto-fit,minmax(9rem,1fr));gap:.6rem;margin-bottom:1rem}}
.tarjeta{{background:#fff;border:1px solid #dde1e7;border-radius:6px;padding:.6rem .8rem}}
.tarjeta b{{display:block;font-size:1.25rem;font-variant-numeric:tabular-nums}} .tarjeta span{{color:#5b6472;font-size:.8rem}}
.alerta{{background:#fde8e8;border-left:4px solid #c81e1e;padding:.6rem .8rem}} .ok{{background:#e6f4ea;border-left:4px solid #1e7b34;padding:.6rem .8rem}}
table{{border-collapse:collapse;width:100%;background:#fff;font-size:.85rem}} th,td{{border-bottom:1px solid #e5e8ec;padding:.35rem .5rem;text-align:left}}
th{{background:#eef0f3}} .n{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}}
.barra{{display:inline-block;height:.6em;background:#3b6fd8;border-radius:2px;vertical-align:middle}}
</style></head><body>
<h1>Agente de soporte: costo, latencia y errores</h1>
<p class="sub">{len(lineas)} solicitudes leídas de spans de OpenTelemetry. Precios de ejemplo: US$ {PRECIO_ENTRADA:.2f} por millón de tokens de entrada y US$ {PRECIO_SALIDA:.2f} por millón de salida.</p>
<div class="tarjetas">{''.join(f'<div class=tarjeta><span>{r}</span><b>{v}</b></div>' for r, v in tarjetas)}</div>
{alerta}
<table><thead><tr><th>Hora</th><th>Sesión</th><th>Duración</th><th>Llamadas</th><th>Herramientas</th><th>Entrada</th><th>Salida</th><th>Caché</th><th>Costo US$</th><th>Errores</th></tr></thead>
<tbody>{cuerpo}</tbody></table></body></html>""", encoding="utf-8")
    return {**total, "excedio": excedio}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archivo", nargs="?", default=str(AQUI / "salida" / "spans_app.jsonl"))
    p.add_argument("--presupuesto", type=float, default=0.02, help="límite de costo del período, en US$")
    args = p.parse_args()
    destino = AQUI / "salida" / "panel.html"
    total = generar(solicitudes(Path(args.archivo)), args.presupuesto, destino)
    print(f"{total['solicitudes']} solicitudes, US$ {total['costo']:.4f}, p50 {total['p50']:.1f} s, "
          f"p95 {total['p95']:.1f} s, {total['cache'] / max(total['entrada'], 1):.0%} de la entrada leída del caché, "
          f"{total['errores']} spans con error -> {destino}")
    if total["excedio"]:
        print(f"ALERTA: presupuesto de US$ {args.presupuesto:.4f} excedido")
        raise SystemExit(1)  # para que un programador o un trabajo de CI lo trate como un error
