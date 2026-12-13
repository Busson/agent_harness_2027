"""Módulo 4: el incidente INC-4127 y las herramientas para investigarlo.

Los datos en datos/ simulan la observabilidad de una tienda: alerta, runbook, logs, métricas por
minuto y la lista de deploys. Los dos patrones del laboratorio (agentes como herramientas y Graph)
usan las mismas herramientas y los mismos prompts de especialista, para que la comparación sea justa.
"""

import csv
import json
import re
from collections import Counter
from pathlib import Path
from typing import Literal

from strands import tool

REGISTROS = Path(__file__).resolve().parent / "datos"
LOGS = [json.loads(linea) for linea in (REGISTROS / "logs.jsonl").read_text(encoding="utf-8").splitlines()]
with (REGISTROS / "metricas.csv").open(encoding="utf-8") as f:
    METRICAS = list(csv.DictReader(f))
DEPLOYS = json.loads((REGISTROS / "deploys.json").read_text(encoding="utf-8"))
SERVICIOS = Literal["checkout", "pagos", "inventario", "catalogo", "busqueda", "cdn", "base_de_datos"]

TAREA = (
    "Investiga el incidente INC-4127. Indica la severidad según el runbook, la causa raíz con las evidencias "
    "(horarios, versiones, mensajes) y la primera acción recomendada."
)


@tool
def leer_alerta() -> str:
    """Lee la alerta del incidente INC-4127: síntoma, hora de inicio y servicios involucrados."""
    return (REGISTROS / "alerta.md").read_text(encoding="utf-8")


@tool
def runbook_leer() -> str:
    """Lee el runbook de errores en checkout: criterios de severidad y primeros pasos."""
    return (REGISTROS / "runbook.md").read_text(encoding="utf-8")


@tool
def logs_buscar(
    servicio: SERVICIOS | None = None,
    nivel: Literal["INFO", "WARN", "ERROR"] | None = None,
    desde: str | None = None,
    hasta: str | None = None,
    texto: str | None = None,
    limite: int = 20,
) -> dict:
    """Busca en los logs de 2026-12-09, de las 13:00 a las 14:45, y devuelve conteos y ejemplos.

    El resultado incluye el total encontrado, el conteo por servicio y por mensaje (los más
    frecuentes primero) y hasta `limite` líneas de ejemplo. Comienza por los conteos.

    Args:
        servicio: Filtra por servicio.
        nivel: Filtra por nivel del log.
        desde: Hora inicial, inclusive, como "14:00" o "2026-12-09T14:00".
        hasta: Hora final, inclusive, en el mismo formato.
        texto: Fragmento que debe contener el mensaje, sin distinguir mayúsculas de minúsculas.
        limite: Cuántas líneas de ejemplo devolver, de 0 a 50.
    """
    hallazgos = [
        linea
        for linea in LOGS
        if (not servicio or linea["servicio"] == servicio)
        and (not nivel or linea["nivel"] == nivel)
        and (not desde or linea["ts"] >= _hora(desde))
        and (not hasta or linea["ts"] <= _hora(hasta) + ":59")
        and (not texto or texto.lower() in linea["mensaje"].lower())
    ]
    mensajes = Counter(f"{l['servicio']} {l['nivel']}: {_sin_numeros(l['mensaje'])}" for l in hallazgos)
    return {
        "encontrados": len(hallazgos),
        "por_servicio": dict(Counter(l["servicio"] for l in hallazgos).most_common()),
        "mensajes_mas_frecuentes": dict(mensajes.most_common(8)),
        "primera": hallazgos[0] if hallazgos else None,
        "ejemplos": hallazgos[: max(0, min(limite, 50))],
    }


@tool
def metricas_consultar(servicio: SERVICIOS, metrica: str | None = None, desde: str | None = None, hasta: str | None = None) -> dict:
    """Resume las métricas por minuto de un servicio: mínimo, máximo, promedio y cuándo cambió de nivel.

    Métricas existentes: tasa_error_pct, latencia_p95_ms, conexiones_db_en_uso, solicitudes_por_minuto, cpu_pct.
    No todos los servicios tienen todas. Sin `metrica`, resume todas las del servicio.

    Args:
        servicio: Servicio que se consultará.
        metrica: Una sola métrica, como "tasa_error_pct".
        desde: Hora inicial, como "13:30".
        hasta: Hora final, como "14:30".
    """
    lineas = [
        m
        for m in METRICAS
        if m["servicio"] == servicio
        and (not metrica or m["metrica"] == metrica)
        and (not desde or m["minuto"] >= _hora(desde))
        and (not hasta or m["minuto"] <= _hora(hasta))
    ]
    if not lineas:
        existentes = sorted({m["metrica"] for m in METRICAS if m["servicio"] == servicio})
        raise ValueError(f"No se encontró nada. Métricas de {servicio}: {', '.join(existentes)}.")
    resumen = {}
    for nombre in sorted({m["metrica"] for m in lineas}):
        serie = [(m["minuto"][11:16], float(m["valor"])) for m in lineas if m["metrica"] == nombre]
        valores = [v for _, v in serie]
        resumen[nombre] = {
            "minimo": min(valores),
            "maximo": max(valores),
            "media": round(sum(valores) / len(valores), 2),
            "cambios_de_nivel": _cambios(serie),
        }
    return {"servicio": servicio, "metricas": resumen}


@tool
def deploys_listar(desde: str | None = None, servicio: SERVICIOS | None = None) -> list[dict]:
    """Lista los deploys recientes con hora, versión, autor y el resumen de los cambios.

    Args:
        desde: Solo deploys a partir de esta hora de 2026-12-09, como "12:00".
        servicio: Solo deploys de este servicio.
    """
    return [
        d
        for d in DEPLOYS
        if (not desde or d["inicio"] >= _hora(desde)) and (not servicio or d["servicio"] == servicio)
    ]


def _hora(texto: str) -> str:
    texto = texto.strip()
    return texto[:16] if "T" in texto else f"2026-12-09T{texto[:5]}"


def _sin_numeros(mensaje: str) -> str:
    return re.sub(r"\d+(\.\d+)?", "N", mensaje)


def _cambios(serie: list[tuple[str, float]]) -> list[str]:
    """Minutos en los que el valor saltó (3 veces o más) con respecto al promedio de los 5 minutos anteriores
    y permaneció en el nuevo nivel durante los 2 minutos siguientes."""

    def salto(antes: float, valor: float) -> bool:
        return abs(valor - antes) > 1 and (valor >= 3 * antes or valor <= antes / 3)

    marcos = []
    for i in range(5, len(serie) - 2):
        antes = sum(v for _, v in serie[i - 5 : i]) / 5
        if all(salto(antes, serie[j][1]) for j in (i, i + 1, i + 2)):
            if not marcos or marcos[-1][0] < i - 5:
                despues = sum(v for _, v in serie[i : i + 3]) / 3
                marcos.append((i, f"{serie[i][0]}: de ~{antes:.0f} a ~{despues:.0f}"))
    return [texto for _, texto in marcos]


def verificar(texto: str) -> dict:
    """Comprueba la respuesta contra la causa real: el deploy de pagos v2.31.0 redujo el pool de conexiones a 5."""
    t = texto.lower()
    return {
        "version": "2.31.0" in t,
        "pool": "pool" in t,
        "rollback": any(p in t for p in ("rollback", "revertir", "reviert", "reversión", "2.30.4")),
        "sev2": "sev2" in t.replace("-", "").replace(" ", ""),
    }


def acierto(texto: str) -> str:
    item_list = verificar(texto)
    return f"{sum(item_list.values())}/{len(item_list)} ({', '.join(k for k, v in item_list.items() if v) or 'nada'})"


ESPECIALISTAS = {
    "analista_logs": (
        "Analizas logs de producción. Encuentra los errores que comenzaron junto con el síntoma, "
        "el servicio de origen y el mensaje exacto. Separa causa de consecuencia. Responde en hasta 8 líneas.",
        [logs_buscar],
    ),
    "analista_metricas": (
        "Analizas métricas de producción. Encuentra qué cambió de nivel cerca del inicio del síntoma "
        "y en qué minuto. Ignora lo que cambió en otro horario. Responde en hasta 8 líneas.",
        [metricas_consultar],
    ),
    "analista_cambios": (
        "Analizas cambios recientes en producción. Encuentra los deploys que coinciden con el inicio del "
        "síntoma y qué cambió cada uno en la configuración. Responde en hasta 8 líneas.",
        [deploys_listar],
    ),
}
