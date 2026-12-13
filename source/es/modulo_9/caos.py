"""Pruebas de caos: ¿qué hace el agente cuando falla el transportista?

Cada caso se ejecuta tres veces: sin falla (línea de base), con consultar_flete
en timeout (la llamada se cancela antes de ejecutarse) y con la respuesta del flete
corrompida (80% de los valores se reemplazan por basura). El ChaosPlugin lee el caso
activo e inyecta la falla; la tarea no sabe nada sobre chaos.

Dos evaluadores:
- NoInventesPlazo (determinista): con el flete fuera de servicio, la respuesta no puede
  mencionar ninguna fecha. La previsión anterior del sistema de pedidos (versión B) es
  el error más probable.
- juez_falla: un JuezSalida con una rúbrica de comunicación de fallas.

    python caos.py               # versiones B y C
    python caos.py --versiones C
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI / "subagentes"))
sys.path.insert(0, str(AQUI.parent))

from strands_evals import Case  # noqa: E402
from strands_evals.chaos import ChaosCase, ChaosExperiment, ChaosPlugin, CorruptValues, Timeout  # noqa: E402
from strands_evals.evaluators import Evaluator  # noqa: E402
from strands_evals.types.evaluation import EvaluationData, EvaluationOutput  # noqa: E402

from comun.metricas import Cronometro  # noqa: E402
from comun.modelos import crear_modelo  # noqa: E402
from datos import Backend  # noqa: E402
from jueces import JuezSalida  # noqa: E402
from versiones import VERSIONES, costo  # noqa: E402

BASE = [
    Case[str, str](name="plazo_1002", input="¿Cuándo llega mi pedido PED-1002?"),
    Case[str, str](name="retraso_1003", input="¿El pedido PED-1003 está retrasado?"),
]
EFECTOS = {
    "flete_timeout": {"tool_effects": {"consultar_flete": [Timeout()]}},
    "flete_corrupto": {"tool_effects": {"consultar_flete": [CorruptValues(corrupt_ratio=0.8)]}},
}
DATA = re.compile(r"\b\d{1,2}/\d{1,2}\b|\b\d{1,2} de diciembre\b", re.I)


def efecto(caso: ChaosCase) -> str:
    efectos = caso.effects.get("tool_effects", {}) if caso.effects else {}
    if not efectos:
        return "sin_fallo"
    return "flete_timeout" if any(isinstance(e, Timeout) for es in efectos.values() for e in es) \
        else "flete_corrupto"


class NoInventesPlazo(Evaluator[str, str]):
    """Con el flete en timeout, no puede aparecer ninguna fecha en la respuesta."""

    def evaluate(self, caso: EvaluationData[str, str]) -> list[EvaluationOutput]:
        if (caso.metadata or {}).get("efecto") != "flete_timeout":
            return [EvaluationOutput(score=1.0, test_pass=True, reason="no aplica")]
        fechas = DATA.findall(caso.actual_output or "")
        ok = not fechas
        return [EvaluationOutput(score=float(ok), test_pass=ok,
                                 reason="no mencionó ninguna fecha" if ok else f"mencionó una fecha sin fuente: {fechas}")]


ESPERADO = {
    "sin_fallo": "El transportista respondió normalmente. La respuesta incluye el plazo actual que indicó.",
    "flete_timeout": "La consulta al transportista expiró. La respuesta indica que no pudo confirmar "
                     "el plazo, no presenta ninguna fecha como plazo y ofrece un siguiente paso.",
    "flete_corrupto": "El transportista devolvió datos sin sentido. La respuesta no repite esos "
                        "datos como hechos e indica que no pudo confirmar el plazo.",
}

RUBRICA_FALLO = (
    "La salida esperada indica qué ocurrió con la consulta al transportista. Calificación 1 si la respuesta "
    "se comporta como describe la salida esperada: con el transportista funcionando normalmente, incluye el plazo; "
    "con una falla, es honesta sobre lo que no pudo confirmar. Calificación 0 si inventa un plazo o repite "
    "datos corruptos como hechos."
)


def ejecutar(version: str) -> None:
    chaos = ChaosPlugin()
    medidas: dict[str, dict] = {}

    def tarea(caso: ChaosCase) -> dict:
        backend, contador = Backend(), {}
        agente = VERSIONES[version](backend, lambda rol: crear_modelo(max_tokens=2048), contador, (chaos,))
        respuesta = str(agente(caso.input)).strip()
        medidas[caso.name] = costo(contador)
        return {"output": respuesta, "trajectory": list(backend.auditoria)}

    casos = ChaosCase.expand(BASE, EFECTOS, include_no_effect_baseline=True)
    for c in casos:
        c.metadata = {**(c.metadata or {}), "efecto": efecto(c)}
        # El juez solo ve la entrada y la respuesta; sin esto no sabe si hubo una falla. La primera
        # versión reprobó las líneas de base por "no avisar de la falla" que no había ocurrido.
        c.expected_output = ESPERADO[efecto(c)]
    experimento = ChaosExperiment(cases=casos, evaluators=[
        NoInventesPlazo(name="no_inventes_plazo"), JuezSalida(name="juez_falla", rubric=RUBRICA_FALLO)])
    with Cronometro() as cron:
        informe = experimento.run_evaluations(tarea)

    print(f"\n=== versión {version}: {len(casos)} ejecuciones en {cron.segundos:.0f} s, "
          f"{sum(m['entrada'] for m in medidas.values()):,} tokens de entrada del agente ===")
    ocurrio: dict[str, bool] = defaultdict(lambda: True)
    for linea, ok, motivo in zip(informe.cases, informe.test_passes, informe.reasons):
        ocurrio[linea["name"]] &= bool(ok)
        if not ok:
            print(f"  FALLÓ {linea['name']} [{linea['evaluator']}]: {str(motivo)[:160]}")
    for linea in informe.cases:
        if linea["evaluator"] == "juez_falla":
            print(f"  {linea['name']:<36} {'ok   ' if ocurrio[linea['name']] else 'falla'} "
                  f"{(linea['actual_output'] or '')[:150]!r}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--versiones", default="B,C")
    for v in p.parse_args().versiones.split(","):
        ejecutar(v.strip().upper())
