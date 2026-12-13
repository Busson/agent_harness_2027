"""A tarefa que o Strands Evals avalia: o agente de suporte com especialista de frete.

Usa as versões de subagentes/versoes.py. A variável VERSAO escolhe qual (padrão C).
É a mesma tarefa no script e no CLI:

    strands-evals run experimentos/suporte.json --task tarefa:tarefa ...
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI / "subagentes"))
sys.path.insert(0, str(AQUI.parent))

from comum.modelos import criar_modelo  # noqa: E402
from dados import Backend  # noqa: E402
from versoes import VERSOES, custo  # noqa: E402

# Custo por caso, para quem quiser somar depois (nome do caso -> métricas).
MEDIDAS: dict[str, dict] = {}


def construir(backend: Backend, contador: dict):
    versao = os.environ.get("VERSAO", "C").upper()
    return VERSOES[versao](backend, lambda papel: criar_modelo(max_tokens=2048), contador)


def tarefa(caso) -> dict:
    backend = Backend()
    contador: dict = {}
    agente = construir(backend, contador)
    resposta = str(agente(caso.input)).strip()
    MEDIDAS[caso.name] = custo(contador)
    return {"output": resposta, "trajectory": list(backend.auditoria)}
