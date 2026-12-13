"""The task evaluated by Strands Evals: the support agent with a shipping specialist.

Uses the subagent versions from subagents/versions.py. The VERSION variable selects which one (default C).
It is the same task in the script and the CLI:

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

# Cost per case, for anyone who wants to add it up later (case name -> metrics).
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
