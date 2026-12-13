"""Módulo 4: o incidente INC-4127 e as ferramentas para investigá-lo.

Os dados em dados/ simulam a observabilidade de uma loja: alerta, runbook, logs, métricas por
minuto e a lista de deploys. Os dois padrões do laboratório (agentes como ferramentas e Graph)
usam as mesmas ferramentas e os mesmos prompts de especialista, para a comparação ser justa.
"""

import csv
import json
import re
from collections import Counter
from pathlib import Path
from typing import Literal

from strands import tool

DADOS = Path(__file__).resolve().parent / "dados"
LOGS = [json.loads(linha) for linha in (DADOS / "logs.jsonl").read_text(encoding="utf-8").splitlines()]
with (DADOS / "metricas.csv").open(encoding="utf-8") as f:
    METRICAS = list(csv.DictReader(f))
DEPLOYS = json.loads((DADOS / "deploys.json").read_text(encoding="utf-8"))
SERVICOS = Literal["checkout", "pagamentos", "estoque", "catalogo", "busca", "cdn", "banco"]

TAREFA = (
    "Investigue o incidente INC-4127. Diga a severidade pelo runbook, a causa raiz com as evidências "
    "(horários, versões, mensagens) e a primeira ação recomendada."
)


@tool
def alerta_ler() -> str:
    """Lê o alerta do incidente INC-4127: sintoma, horário de início e serviços envolvidos."""
    return (DADOS / "alerta.md").read_text(encoding="utf-8")


@tool
def runbook_ler() -> str:
    """Lê o runbook de erros no checkout: critérios de severidade e primeiros passos."""
    return (DADOS / "runbook.md").read_text(encoding="utf-8")


@tool
def logs_buscar(
    servico: SERVICOS | None = None,
    nivel: Literal["INFO", "WARN", "ERROR"] | None = None,
    desde: str | None = None,
    ate: str | None = None,
    texto: str | None = None,
    limite: int = 20,
) -> dict:
    """Busca nos logs de 2026-12-09, das 13:00 às 14:45, e devolve contagens e exemplos.

    O retorno traz o total encontrado, a contagem por serviço e por mensagem (as mais
    frequentes primeiro) e até `limite` linhas de exemplo. Comece pelas contagens.

    Args:
        servico: Filtra por serviço.
        nivel: Filtra por nível do log.
        desde: Horário inicial, inclusive, como "14:00" ou "2026-12-09T14:00".
        ate: Horário final, inclusive, no mesmo formato.
        texto: Trecho que a mensagem deve conter, sem diferenciar maiúsculas.
        limite: Quantas linhas de exemplo devolver, de 0 a 50.
    """
    achados = [
        linha
        for linha in LOGS
        if (not servico or linha["servico"] == servico)
        and (not nivel or linha["nivel"] == nivel)
        and (not desde or linha["ts"] >= _horario(desde))
        and (not ate or linha["ts"] <= _horario(ate) + ":59")
        and (not texto or texto.lower() in linha["mensagem"].lower())
    ]
    mensagens = Counter(f"{l['servico']} {l['nivel']}: {_sem_numeros(l['mensagem'])}" for l in achados)
    return {
        "encontrados": len(achados),
        "por_servico": dict(Counter(l["servico"] for l in achados).most_common()),
        "mensagens_mais_frequentes": dict(mensagens.most_common(8)),
        "primeira": achados[0] if achados else None,
        "exemplos": achados[: max(0, min(limite, 50))],
    }


@tool
def metricas_consultar(servico: SERVICOS, metrica: str | None = None, desde: str | None = None, ate: str | None = None) -> dict:
    """Resume as métricas por minuto de um serviço: mínimo, máximo, média e quando o valor mudou de patamar.

    Métricas existentes: taxa_erro_pct, latencia_p95_ms, conexoes_db_em_uso, requisicoes_por_min, cpu_pct.
    Nem todo serviço tem todas. Sem `metrica`, resume todas as do serviço.

    Args:
        servico: Serviço a consultar.
        metrica: Uma métrica só, como "taxa_erro_pct".
        desde: Horário inicial, como "13:30".
        ate: Horário final, como "14:30".
    """
    linhas = [
        m
        for m in METRICAS
        if m["servico"] == servico
        and (not metrica or m["metrica"] == metrica)
        and (not desde or m["minuto"] >= _horario(desde))
        and (not ate or m["minuto"] <= _horario(ate))
    ]
    if not linhas:
        existentes = sorted({m["metrica"] for m in METRICAS if m["servico"] == servico})
        raise ValueError(f"Nada encontrado. Métricas de {servico}: {', '.join(existentes)}.")
    resumo = {}
    for nome in sorted({m["metrica"] for m in linhas}):
        serie = [(m["minuto"][11:16], float(m["valor"])) for m in linhas if m["metrica"] == nome]
        valores = [v for _, v in serie]
        resumo[nome] = {
            "minimo": min(valores),
            "maximo": max(valores),
            "media": round(sum(valores) / len(valores), 2),
            "mudancas_de_patamar": _mudancas(serie),
        }
    return {"servico": servico, "metricas": resumo}


@tool
def deploys_listar(desde: str | None = None, servico: SERVICOS | None = None) -> list[dict]:
    """Lista os deploys recentes com horário, versão, autor e o resumo das mudanças.

    Args:
        desde: Só deploys a partir deste horário de 2026-12-09, como "12:00".
        servico: Só deploys deste serviço.
    """
    return [
        d
        for d in DEPLOYS
        if (not desde or d["inicio"] >= _horario(desde)) and (not servico or d["servico"] == servico)
    ]


def _horario(texto: str) -> str:
    texto = texto.strip()
    return texto[:16] if "T" in texto else f"2026-12-09T{texto[:5]}"


def _sem_numeros(mensagem: str) -> str:
    return re.sub(r"\d+(\.\d+)?", "N", mensagem)


def _mudancas(serie: list[tuple[str, float]]) -> list[str]:
    """Minutos em que o valor saltou (3 vezes ou mais) em relação à média dos 5 minutos anteriores
    e ficou no novo patamar nos 2 minutos seguintes."""

    def saltou(antes: float, valor: float) -> bool:
        return abs(valor - antes) > 1 and (valor >= 3 * antes or valor <= antes / 3)

    marcos = []
    for i in range(5, len(serie) - 2):
        antes = sum(v for _, v in serie[i - 5 : i]) / 5
        if all(saltou(antes, serie[j][1]) for j in (i, i + 1, i + 2)):
            if not marcos or marcos[-1][0] < i - 5:
                depois = sum(v for _, v in serie[i : i + 3]) / 3
                marcos.append((i, f"{serie[i][0]}: de ~{antes:.0f} para ~{depois:.0f}"))
    return [texto for _, texto in marcos]


def conferir(texto: str) -> dict:
    """Confere a resposta contra a causa real: o deploy pagamentos v2.31.0 reduziu o pool de conexões para 5."""
    t = texto.lower()
    return {
        "versao": "2.31.0" in t,
        "pool": "pool" in t,
        "rollback": any(p in t for p in ("rollback", "reverter", "reverta", "2.30.4")),
        "sev2": "sev2" in t.replace("-", "").replace(" ", ""),
    }


def acerto(texto: str) -> str:
    itens = conferir(texto)
    return f"{sum(itens.values())}/{len(itens)} ({', '.join(k for k, v in itens.items() if v) or 'nada'})"


ESPECIALISTAS = {
    "analista_logs": (
        "Você analisa logs de produção. Encontre os erros que começaram junto com o sintoma, "
        "o serviço de origem e a mensagem exata. Separe causa de consequência. Responda em até 8 linhas.",
        [logs_buscar],
    ),
    "analista_metricas": (
        "Você analisa métricas de produção. Encontre o que mudou de patamar perto do início do sintoma "
        "e em que minuto. Ignore o que mudou em outro horário. Responda em até 8 linhas.",
        [metricas_consultar],
    ),
    "analista_mudancas": (
        "Você analisa mudanças recentes em produção. Encontre os deploys que coincidem com o início do "
        "sintoma e o que cada um mudou de configuração. Responda em até 8 linhas.",
        [deploys_listar],
    ),
}
