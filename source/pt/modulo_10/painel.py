"""Módulo 10, laboratório: um painel de custo, latência e erros a partir dos traces.

Lê os spans gravados por telemetria.py (um JSON por linha) e gera saida/painel.html:
uma linha por requisição (span invoke_agent), com sessão, duração, chamadas ao modelo,
ferramentas, tokens, tokens lidos do cache e custo. Em cima, os totais, a latência
p50 e p95, e o alerta de orçamento: vermelho quando o custo do período passa do limite.

É o mesmo que um painel no Grafana, no Langfuse ou no CloudWatch faria com esses spans
via OTLP. Aqui ele é um arquivo, para rodar sem nenhum serviço.

    python -m modulo_10.painel                       # saida/spans_app.jsonl
    python -m modulo_10.painel saida/spans_demo.jsonl --orcamento 0.01
"""

from __future__ import annotations

import argparse
import html
import json
import statistics
import time
from collections import defaultdict
from pathlib import Path

from modulo_10.agente import PRECO_ENTRADA, PRECO_SAIDA, custo_usd

AQUI = Path(__file__).resolve().parent


def requisicoes(arquivo: Path) -> list[dict]:
    spans = [json.loads(l) for l in arquivo.read_text(encoding="utf-8").splitlines() if l.strip()]
    por_trace: dict[str, list] = defaultdict(list)
    for s in spans:
        por_trace[s["trace_id"]].append(s)
    linhas = []
    for trace, ss in por_trace.items():
        raiz = next((s for s in ss if s["nome"].startswith("invoke_agent")), None)
        if raiz is None:
            continue
        a = raiz["atributos"]
        chats = [s for s in ss if s["nome"] == "chat"]
        ferramentas = [s for s in ss if s["nome"].startswith("execute_tool")]
        erros = [s for s in ss if s["status"] == "ERROR" or s["atributos"].get("gen_ai.tool.status") == "error"]
        entrada, saida = a.get("gen_ai.usage.input_tokens", 0), a.get("gen_ai.usage.output_tokens", 0)
        linhas.append({
            "quando": raiz["inicio"], "trace": trace[:8], "sessao": a.get("session.id", "-"),
            "segundos": raiz["fim"] - raiz["inicio"], "chamadas": len(chats),
            "ferramentas": [f["atributos"].get("gen_ai.tool.name") for f in ferramentas],
            "entrada": entrada, "saida": saida, "cache": a.get("gen_ai.usage.cache_read_input_tokens", 0),
            "custo": custo_usd(entrada, saida), "erros": len(erros),
            "modelo_mais_lento": max((c["fim"] - c["inicio"] for c in chats), default=0),
        })
    return sorted(linhas, key=lambda l: l["quando"])


def milhar(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def percentil(valores: list[float], p: float) -> float:
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    return ordenados[min(len(ordenados) - 1, round(p * (len(ordenados) - 1)))]


def gerar(linhas: list[dict], orcamento: float, destino: Path) -> dict:
    duracoes = [l["segundos"] for l in linhas]
    total = {"requisicoes": len(linhas), "custo": sum(l["custo"] for l in linhas),
             "entrada": sum(l["entrada"] for l in linhas), "saida": sum(l["saida"] for l in linhas),
             "cache": sum(l["cache"] for l in linhas), "erros": sum(l["erros"] for l in linhas),
             "p50": statistics.median(duracoes) if duracoes else 0, "p95": percentil(duracoes, 0.95)}
    estourou = total["custo"] > orcamento
    cartoes = [
        ("Requisições", f"{total['requisicoes']}"),
        ("Custo", f"US$ {total['custo']:.4f}"),
        ("Orçamento", f"US$ {orcamento:.4f}"),
        ("Latência p50", f"{total['p50']:.1f} s"),
        ("Latência p95", f"{total['p95']:.1f} s"),
        ("Tokens de entrada", milhar(total["entrada"])),
        ("Lidos do cache", f"{total['cache'] / max(total['entrada'], 1):.0%}"),
        ("Spans com erro", f"{total['erros']}"),
    ]
    maior = max((l["custo"] for l in linhas), default=1) or 1
    corpo = "".join(
        f"<tr><td>{time.strftime('%H:%M:%S', time.localtime(l['quando']))}</td><td>{html.escape(l['sessao'])}</td>"
        f"<td class=n>{l['segundos']:.1f} s</td><td class=n>{l['chamadas']}</td>"
        f"<td>{html.escape(', '.join(l['ferramentas']) or '-')}</td>"
        f"<td class=n>{milhar(l['entrada'])}</td><td class=n>{milhar(l['saida'])}</td><td class=n>{milhar(l['cache'])}</td>"
        f"<td class=n><span class=barra style='width:{l['custo'] / maior * 6:.2f}em'></span> {l['custo']:.4f}</td>"
        f"<td class=n>{l['erros'] or ''}</td></tr>"
        for l in linhas)
    alerta = (f"<p class='alerta'>Orçamento estourado: US$ {total['custo']:.4f} gastos, limite de "
              f"US$ {orcamento:.4f}.</p>" if estourou else
              f"<p class='ok'>Dentro do orçamento: {total['custo'] / orcamento:.0%} de US$ {orcamento:.4f}.</p>")
    destino.write_text(f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Painel do agente de suporte</title><style>
body{{font:15px/1.4 system-ui,sans-serif;margin:2rem;color:#1d2430;background:#f6f7f9}}
h1{{font-size:1.4rem;margin:0 0 .3rem}} .sub{{color:#5b6472;margin:0 0 1.2rem}}
.cartoes{{display:grid;grid-template-columns:repeat(auto-fit,minmax(9rem,1fr));gap:.6rem;margin-bottom:1rem}}
.cartao{{background:#fff;border:1px solid #dde1e7;border-radius:6px;padding:.6rem .8rem}}
.cartao b{{display:block;font-size:1.25rem;font-variant-numeric:tabular-nums}} .cartao span{{color:#5b6472;font-size:.8rem}}
.alerta{{background:#fde8e8;border-left:4px solid #c81e1e;padding:.6rem .8rem}} .ok{{background:#e6f4ea;border-left:4px solid #1e7b34;padding:.6rem .8rem}}
table{{border-collapse:collapse;width:100%;background:#fff;font-size:.85rem}} th,td{{border-bottom:1px solid #e5e8ec;padding:.35rem .5rem;text-align:left}}
th{{background:#eef0f3}} .n{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}}
.barra{{display:inline-block;height:.6em;background:#3b6fd8;border-radius:2px;vertical-align:middle}}
</style></head><body>
<h1>Agente de suporte: custo, latência e erros</h1>
<p class="sub">{len(linhas)} requisições lidas de spans OpenTelemetry. Preços de exemplo: US$ {PRECO_ENTRADA:.2f} por milhão de tokens de entrada e US$ {PRECO_SAIDA:.2f} por milhão de saída.</p>
<div class="cartoes">{''.join(f'<div class=cartao><span>{r}</span><b>{v}</b></div>' for r, v in cartoes)}</div>
{alerta}
<table><thead><tr><th>Hora</th><th>Sessão</th><th>Duração</th><th>Chamadas</th><th>Ferramentas</th><th>Entrada</th><th>Saída</th><th>Cache</th><th>Custo US$</th><th>Erros</th></tr></thead>
<tbody>{corpo}</tbody></table></body></html>""", encoding="utf-8")
    return {**total, "estourou": estourou}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("arquivo", nargs="?", default=str(AQUI / "saida" / "spans_app.jsonl"))
    p.add_argument("--orcamento", type=float, default=0.02, help="limite de custo do período, em US$")
    args = p.parse_args()
    destino = AQUI / "saida" / "painel.html"
    total = gerar(requisicoes(Path(args.arquivo)), args.orcamento, destino)
    print(f"{total['requisicoes']} requisições, US$ {total['custo']:.4f}, p50 {total['p50']:.1f} s, "
          f"p95 {total['p95']:.1f} s, {total['cache'] / max(total['entrada'], 1):.0%} da entrada lida do cache, "
          f"{total['erros']} spans com erro -> {destino}")
    if total["estourou"]:
        print(f"ALERTA: orçamento de US$ {args.orcamento:.4f} estourado")
        raise SystemExit(1)  # para um agendador ou um job de CI tratar como falha
