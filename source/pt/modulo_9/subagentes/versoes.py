"""As três versões do agente de suporte.

A: orquestrador + subagente especialista de frete chamado como ferramenta
   (passo intermediário recomendado pelo artigo).
B: loop único. O prompt do especialista virou a skill entrega-e-frete,
   carregada sob demanda pelo plugin AgentSkills, e as chamadas de dados viraram
   ferramentas do agente principal.
C: igual à B, com a correção feita dentro da ferramenta: consultar_pedido não
   devolve mais a previsão original, então a única fonte de prazo é o frete.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from strands import Agent
from strands.hooks import BeforeModelCallEvent
from strands.vended_plugins.skills import AgentSkills

from dados import Backend
from ferramentas import criar_ferramentas

PASTA_SKILLS = Path(__file__).parent / "skills"

PROMPT_SUPORTE_A = """Você é o agente de suporte de uma loja online. Responda em português, em poucas frases.
Use consultar_pedido para status, itens e pagamento.
Para qualquer pergunta sobre entrega, prazo, atraso, valor do frete ou reagendamento,
pergunte ao especialista_frete e responda com base no que ele disser."""

PROMPT_ESPECIALISTA = (PASTA_SKILLS / "entrega-e-frete" / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[2]

PROMPT_SUPORTE_LOOP = """Você é o agente de suporte de uma loja online. Responda em português, em poucas frases.
Antes de responder, faça um plano curto e revise conforme os resultados chegarem.
Você pode chamar várias ferramentas no mesmo turno. Quando a pergunta se encaixar na
descrição de uma skill disponível, carregue a skill antes de responder."""

# Fábrica de modelo: recebe o papel ("suporte" ou "especialista") e devolve um Model.
FabricaModelo = Callable[[str], object]


def _contar_chamadas(agente: Agent, contador: dict) -> None:
    """Conta as chamadas ao modelo e guarda o agente para somar tokens e latência depois.

    Na versão A entram os dois agentes: o orquestrador e o especialista. O custo
    do subagente fica escondido se você olhar só o resultado do agente principal."""

    def ao_chamar_modelo(_evento: BeforeModelCallEvent) -> None:
        contador["chamadas_modelo"] = contador.get("chamadas_modelo", 0) + 1

    agente.hooks.add_callback(BeforeModelCallEvent, ao_chamar_modelo)
    contador.setdefault("agentes", []).append(agente)


def custo(contador: dict) -> dict:
    """Soma tokens e latência de modelo de todos os agentes de uma execução.

    Usa event_loop_metrics.accumulated_usage e accumulated_metrics, que o Strands
    acumula a partir do evento "metadata" de cada chamada ao modelo."""
    total = {"chamadas": contador.get("chamadas_modelo", 0), "entrada": 0, "saida": 0, "latencia_ms": 0}
    for agente in contador.get("agentes", []):
        m = agente.event_loop_metrics
        total["entrada"] += m.accumulated_usage["inputTokens"]
        total["saida"] += m.accumulated_usage["outputTokens"]
        total["latencia_ms"] += m.accumulated_metrics["latencyMs"]
    return total


def versao_a(backend: Backend, modelo: FabricaModelo, contador: dict, plugins: tuple = ()) -> Agent:
    consultar_pedido, consultar_frete, reagendar_entrega = criar_ferramentas(backend)
    especialista = Agent(
        name="especialista_frete",
        model=modelo("especialista"),
        system_prompt=PROMPT_ESPECIALISTA,
        tools=[consultar_frete, reagendar_entrega],
        plugins=list(plugins),
        callback_handler=None,
    )
    _contar_chamadas(especialista, contador)
    suporte = Agent(
        name="suporte",
        model=modelo("suporte"),
        system_prompt=PROMPT_SUPORTE_A,
        tools=[
            consultar_pedido,
            especialista.as_tool(
                name="especialista_frete",
                description="Especialista de frete: prazo atual de entrega, atraso, valor do frete e reagendamento.",
            ),
        ],
        plugins=list(plugins),
        callback_handler=None,
    )
    _contar_chamadas(suporte, contador)
    return suporte


def versao_b(backend: Backend, modelo: FabricaModelo, contador: dict, plugins: tuple = (), *,
             pedido_mostra_previsao: bool = True) -> Agent:
    ferramentas = criar_ferramentas(backend, pedido_mostra_previsao=pedido_mostra_previsao)
    suporte = Agent(
        name="suporte",
        model=modelo("suporte"),
        system_prompt=PROMPT_SUPORTE_LOOP,
        tools=list(ferramentas),
        plugins=[AgentSkills(skills=str(PASTA_SKILLS)), *plugins],
        callback_handler=None,
    )
    _contar_chamadas(suporte, contador)
    return suporte


def versao_c(backend: Backend, modelo: FabricaModelo, contador: dict, plugins: tuple = ()) -> Agent:
    return versao_b(backend, modelo, contador, plugins, pedido_mostra_previsao=False)


VERSOES = {"A": versao_a, "B": versao_b, "C": versao_c}