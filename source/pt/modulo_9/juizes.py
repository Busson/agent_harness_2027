"""Avaliadores do laboratório do módulo 9.

Os juízes LLM do Strands Evals usam o Bedrock quando nenhum modelo é passado.
E, num experimento salvo em JSON, o modelo vira só o texto "model_id": ao ler o
arquivo de volta (Experiment.from_file ou strands-evals run), esse texto é
tratado como id do Bedrock. As subclasses abaixo resolvem as duas coisas: sempre
usam o modelo do livro (STRANDS_MODEL) e se salvam com model_id "livro".

No CLI, registre-as com --custom-evaluator juizes:JuizSaida (e as outras).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from strands_evals.evaluators import Evaluator, OutputEvaluator, TrajectoryEvaluator
from strands_evals.types.evaluation import EvaluationData, EvaluationOutput

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comum.modelos import criar_modelo  # noqa: E402


def _modelo_do_livro(model):
    # Um Model já pronto passa direto; texto ou None vira o modelo do livro.
    return criar_modelo() if model is None or isinstance(model, str) else model


class JuizSaida(OutputEvaluator):
    """OutputEvaluator com o modelo do livro."""

    def __init__(self, rubric: str, model=None, **kwargs):
        super().__init__(rubric=rubric, model=_modelo_do_livro(model), **kwargs)

    def to_dict(self) -> dict:
        return {**super().to_dict(), "model_id": "livro"}


class JuizTrajetoria(TrajectoryEvaluator):
    """TrajectoryEvaluator com o modelo do livro."""

    def __init__(self, rubric: str, model=None, **kwargs):
        super().__init__(rubric=rubric, model=_modelo_do_livro(model), **kwargs)

    def to_dict(self) -> dict:
        return {**super().to_dict(), "model_id": "livro"}


DATA = re.compile(r"\b\d{1,2}/\d{1,2}\b")


class RegraFrete(Evaluator[str, str]):
    """Determinístico: só fala de prazo quem consultou o frete.

    Lê a trajetória que a tarefa devolve (o registro de auditoria dos sistemas).
    A regra vale quando o caso diz metadata["precisa_frete"] e também quando a
    resposta cita uma data, mesmo que a pergunta não fosse sobre entrega. A
    primeira versão olhava só o metadado e deixou passar a versão B dizendo
    "previsão de entrega 16/12" numa pergunta de status, sem consultar o frete."""

    def evaluate(self, caso: EvaluationData[str, str]) -> list[EvaluationOutput]:
        cita_data = bool(DATA.search(caso.actual_output or ""))
        if not ((caso.metadata or {}).get("precisa_frete") or cita_data):
            return [EvaluationOutput(score=1.0, test_pass=True, reason="não se aplica")]
        consultou = "consultar_frete" in (caso.actual_trajectory or [])
        return [EvaluationOutput(score=float(consultou), test_pass=consultou,
                                 reason="consultou o frete" if consultou else "respondeu sem consultar o frete")]
