"""Módulo 10: o agente que vai para produção.

É a versão C do módulo 9 (atendente de loja com a skill de entrega e a regra do
prazo dentro da ferramenta), agora com três coisas que produção pede:
- uma sessão salva fora do processo (session_manager), para o harness não guardar estado;
- limites por requisição (turnos e tokens), para um laço que não para não virar conta alta;
- o custo de cada invocação, calculado a partir do uso de tokens.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI.parent / "modulo_9" / "subagentes"))

from strands import Agent  # noqa: E402
from strands.vended_plugins.skills import AgentSkills  # noqa: E402

from comum.modelos import criar_modelo  # noqa: E402
from dados import Backend  # noqa: E402
from ferramentas import criar_ferramentas  # noqa: E402
from versoes import PASTA_SKILLS, PROMPT_SUPORTE_LOOP  # noqa: E402

# Preços por milhão de tokens. VALORES DE EXEMPLO: troque pelos da tabela do seu provedor.
PRECO_ENTRADA = float(os.environ.get("PRECO_ENTRADA_USD_POR_MILHAO", "1.00"))
PRECO_SAIDA = float(os.environ.get("PRECO_SAIDA_USD_POR_MILHAO", "4.00"))

# Limites de uma requisição. Checados antes de cada turno: o laço para com
# stop_reason "limit_turns" ou "limit_total_tokens", sem exceção.
LIMITES = {"turns": int(os.environ.get("LIMITE_TURNOS", "8")),
           "total_tokens": int(os.environ.get("LIMITE_TOKENS", "30000"))}


def custo_usd(tokens_entrada: int, tokens_saida: int) -> float:
    return tokens_entrada / 1e6 * PRECO_ENTRADA + tokens_saida / 1e6 * PRECO_SAIDA


def uso(resultado) -> dict:
    """Tokens e custo de uma invocação (inclui chamadas aninhadas da mesma requisição)."""
    u = resultado.invocation_context.usage
    entrada, saida = u.get("inputTokens", 0), u.get("outputTokens", 0)
    return {"chamadas": u.get("turns_taken", 0), "tokens_entrada": entrada, "tokens_saida": saida,
            "custo_usd": round(custo_usd(entrada, saida), 6), "stop_reason": resultado.stop_reason}


def criar_agente(backend: Backend | None = None, session_manager=None, ferramentas_extras=(),
                 trace_attributes: dict | None = None) -> Agent:
    ferramentas = criar_ferramentas(backend or Backend(), pedido_mostra_previsao=False)
    return Agent(
        name="suporte",
        model=criar_modelo(max_tokens=2048),
        system_prompt=PROMPT_SUPORTE_LOOP,
        tools=[*ferramentas, *ferramentas_extras],
        plugins=[AgentSkills(skills=str(PASTA_SKILLS))],
        session_manager=session_manager,
        trace_attributes=trace_attributes or {},
        callback_handler=None,
    )
