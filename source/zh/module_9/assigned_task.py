"""Strands Evals 评估的任务：带有运输专家的支持智能体。

使用 subagents/versions.py 中的子智能体版本。变量 VERSION 用于选择版本（默认为 C）。
脚本和 CLI 中使用的是同一个任务：

    strands-evals run experiments/support.json --task assigned_task:assigned_task ...
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "subagents"))
sys.path.insert(0, str(HERE.parent))

from common.models import build_model  # noqa: E402
from data import Backend  # noqa: E402
from versions import VERSIONS, cost  # noqa: E402

# 每个案例的成本，供之后汇总（案例名称 -> 指标）。
MEASURES: dict[str, dict] = {}


def build(backend: Backend, counter: dict):
    version = os.environ.get("VERSION", "C").upper()
    return VERSIONS[version](backend, lambda role: build_model(max_tokens=2048), counter)


def assigned_task(case) -> dict:
    backend = Backend()
    counter: dict = {}
    agent = build(backend, counter)
    response_data = str(agent(case.input)).strip()
    MEASURES[case.name] = cost(counter)
    return {"output": response_data, "trajectory": list(backend.audit)}
