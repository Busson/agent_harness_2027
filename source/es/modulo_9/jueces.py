"""Evaluadores del laboratorio del módulo 9.

Los jueces LLM de Strands Evals usan Bedrock cuando no se pasa ningún modelo.
Y, en un experimento guardado en JSON, el modelo se convierte únicamente en el texto "model_id": al leer
el archivo de nuevo (Experiment.from_file o strands-evals run), ese texto se
trata como id de Bedrock. Las subclases siguientes resuelven ambas cosas: siempre
usan el modelo del libro (STRANDS_MODEL) y se guardan con model_id "libro".

En la CLI, regístralas con --custom-evaluator jueces:JuezSalida (y las demás).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from strands_evals.evaluators import Evaluator, OutputEvaluator, TrajectoryEvaluator
from strands_evals.types.evaluation import EvaluationData, EvaluationOutput

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comun.modelos import crear_modelo  # noqa: E402


def _modelo_del_libro(model):
    # Un Model ya preparado pasa directamente; el texto o None se convierten en el modelo del libro.
    return crear_modelo() if model is None or isinstance(model, str) else model


class JuezSalida(OutputEvaluator):
    """OutputEvaluator con el modelo del libro."""

    def __init__(self, rubric: str, model=None, **kwargs):
        super().__init__(rubric=rubric, model=_modelo_del_libro(model), **kwargs)

    def to_dict(self) -> dict:
        return {**super().to_dict(), "model_id": "libro"}


class JuezTrayectoria(TrajectoryEvaluator):
    """TrajectoryEvaluator con el modelo del libro."""

    def __init__(self, rubric: str, model=None, **kwargs):
        super().__init__(rubric=rubric, model=_modelo_del_libro(model), **kwargs)

    def to_dict(self) -> dict:
        return {**super().to_dict(), "model_id": "libro"}


DATA = re.compile(r"\b\d{1,2}/\d{1,2}\b|\b\d{1,2} de diciembre\b", re.I)


class ReglaFlete(Evaluator[str, str]):
    """Determinístico: solo habla del plazo quien consultó el flete.

    Lee la trayectoria que devuelve la tarea (el registro de auditoría de los sistemas).
    La regla se aplica cuando el caso indica metadata["necesita_envio"] y también cuando la
    respuesta cita una fecha, aunque la pregunta no fuera sobre la entrega. La
    primera versión solo miraba los metadatos y dejó pasar la versión B diciendo
    "previsión de entrega 16/12" en una pregunta de estado, sin consultar el flete."""

    def evaluate(self, caso: EvaluationData[str, str]) -> list[EvaluationOutput]:
        cita_fecha = bool(DATA.search(caso.actual_output or ""))
        if not ((caso.metadata or {}).get("necesita_envio") or cita_fecha):
            return [EvaluationOutput(score=1.0, test_pass=True, reason="no se aplica")]
        consulto = "consultar_flete" in (caso.actual_trajectory or [])
        return [EvaluationOutput(score=float(consulto), test_pass=consulto,
                                 reason="consultó el flete" if consulto else "respondió sin consultar el flete")]
