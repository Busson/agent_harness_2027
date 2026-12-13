"""模块 9 实验的评估器。

如果未传入模型，Strands Evals 的 LLM 评判器会使用 Bedrock。
而在保存为 JSON 的实验中，模型会变成只有文本 "model_id"：重新读取文件时
（Experiment.from_file 或 strands-evals run），这段文本会被当作 Bedrock 的 ID。
下面的子类解决了这两个问题：始终使用本书的模型（STRANDS_MODEL），并以 model_id
"book" 保存。

在 CLI 中，使用 --custom-evaluator judges:OutputJudge（以及其他评估器）注册它们。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from strands_evals.evaluators import Evaluator, OutputEvaluator, TrajectoryEvaluator
from strands_evals.types.evaluation import EvaluationData, EvaluationOutput

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.models import build_model  # noqa: E402


def _book_model(model):
    # 已准备好的 Model 直接传递；文本或 None 则转换为本书的模型。
    return build_model() if model is None or isinstance(model, str) else model


class OutputJudge(OutputEvaluator):
    """使用本书模型的 OutputEvaluator。"""

    def __init__(self, rubric: str, model=None, **kwargs):
        super().__init__(rubric=rubric, model=_book_model(model), **kwargs)

    def to_dict(self) -> dict:
        return {**super().to_dict(), "model_id": "book"}


class TrajectoryJudge(TrajectoryEvaluator):
    """使用本书模型的 TrajectoryEvaluator。"""

    def __init__(self, rubric: str, model=None, **kwargs):
        super().__init__(rubric=rubric, model=_book_model(model), **kwargs)

    def to_dict(self) -> dict:
        return {**super().to_dict(), "model_id": "book"}


DATA = re.compile(r"\b\d{1,2}/\d{1,2}\b|12\s*月\s*\d{1,2}\s*日", re.I)


class FreightRule(Evaluator[str, str]):
    """确定性规则：只有查询了运费，才能谈论配送时效。

    读取任务返回的轨迹（系统的审计记录）。当案例包含 metadata["needs_shipping"] 时，
    以及回答中提到日期时，即使问题并非关于配送，这条规则也适用。第一版只检查元数据，
    因此放过了版本 B：在状态查询问题中没有查询运费，却回答“预计配送日期为 16/12”。
    """

    def evaluate(self, case: EvaluationData[str, str]) -> list[EvaluationOutput]:
        cites_date = bool(DATA.search(case.actual_output or ""))
        if not ((case.metadata or {}).get("needs_shipping") or cites_date):
            return [EvaluationOutput(score=1.0, test_pass=True, reason="不适用")]
        consulted = "consult_freight" in (case.actual_trajectory or [])
        return [EvaluationOutput(score=float(consulted), test_pass=consulted,
                                 reason="已查询运费" if consulted else "未查询运费就作答")]
