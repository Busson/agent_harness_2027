"""Las tres versiones del agente de soporte.

A: orquestador + subagente especialista en envíos llamado como herramienta
   (paso intermedio recomendado por el artículo).
B: bucle único. El prompt del especialista se convirtió en la skill entrega-y-flete,
   cargada bajo demanda por el plugin AgentSkills, y las llamadas de datos se convirtieron
   en herramientas del agente principal.
C: igual que B, con la corrección hecha dentro de la herramienta: consultar_pedido ya no
   devuelve la previsión original, por lo que la única fuente del plazo es el envío.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from strands import Agent
from strands.hooks import BeforeModelCallEvent
from strands.vended_plugins.skills import AgentSkills

from datos import Backend
from herramientas import crear_herramientas

CARPETA_SKILLS = Path(__file__).parent / "skills"

PROMPT_SOPORTE_A = """Eres el agente de soporte de una tienda en línea. Responde en español, en pocas frases.
Usa consultar_pedido para consultar el estado, los artículos y el pago.
Para cualquier pregunta sobre la entrega, el plazo, un retraso, el costo del envío o la reprogramación,
pregunta al especialista_flete y responde basándote en lo que diga."""

PROMPT_ESPECIALISTA = (CARPETA_SKILLS / "entrega-y-flete" / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[2]

PROMPT_SOPORTE_LOOP = """Eres el agente de soporte de una tienda en línea. Responde en español, en pocas frases.
Antes de responder, haz un plan breve y revísalo a medida que lleguen los resultados.
Puedes llamar a varias herramientas en el mismo turno. Cuando la pregunta coincida con la
descripción de una skill disponible, carga la skill antes de responder."""

# Fábrica de modelos: recibe el rol ("soporte" o "especialista") y devuelve un Model.
FabricaModelo = Callable[[str], object]


def _contar_llamadas(agente: Agent, contador: dict) -> None:
    """Cuenta las llamadas al modelo y guarda el agente para sumar tokens y latencia después.

    En la versión A entran los dos agentes: el orquestador y el especialista. El costo
    del subagente queda oculto si solo observas el resultado del agente principal."""

    def al_llamar_modelo(_evento: BeforeModelCallEvent) -> None:
        contador["llamadas_modelo"] = contador.get("llamadas_modelo", 0) + 1

    agente.hooks.add_callback(BeforeModelCallEvent, al_llamar_modelo)
    contador.setdefault("agentes", []).append(agente)


def costo(contador: dict) -> dict:
    """Suma los tokens y la latencia del modelo de todos los agentes de una ejecución.

    Usa event_loop_metrics.accumulated_usage y accumulated_metrics, que Strands
    acumula a partir del evento "metadata" de cada llamada al modelo."""
    total = {"llamadas": contador.get("llamadas_modelo", 0), "entrada": 0, "salida": 0, "latencia_ms": 0}
    for agente in contador.get("agentes", []):
        m = agente.event_loop_metrics
        total["entrada"] += m.accumulated_usage["inputTokens"]
        total["salida"] += m.accumulated_usage["outputTokens"]
        total["latencia_ms"] += m.accumulated_metrics["latencyMs"]
    return total


def version_a(backend: Backend, modelo: FabricaModelo, contador: dict, plugins: tuple = ()) -> Agent:
    consultar_pedido, consultar_flete, reagendar_entrega = crear_herramientas(backend)
    especialista = Agent(
        name="especialista_flete",
        model=modelo("especialista"),
        system_prompt=PROMPT_ESPECIALISTA,
        tools=[consultar_flete, reagendar_entrega],
        plugins=list(plugins),
        callback_handler=None,
    )
    _contar_llamadas(especialista, contador)
    soporte = Agent(
        name="soporte",
        model=modelo("soporte"),
        system_prompt=PROMPT_SOPORTE_A,
        tools=[
            consultar_pedido,
            especialista.as_tool(
                name="especialista_flete",
                description="Especialista en envíos: plazo actual de entrega, retraso, costo del envío y reprogramación.",
            ),
        ],
        plugins=list(plugins),
        callback_handler=None,
    )
    _contar_llamadas(soporte, contador)
    return soporte


def version_b(backend: Backend, modelo: FabricaModelo, contador: dict, plugins: tuple = (), *,
             pedido_muestra_prevision: bool = True) -> Agent:
    herramientas = crear_herramientas(backend, pedido_muestra_prevision=pedido_muestra_prevision)
    soporte = Agent(
        name="soporte",
        model=modelo("soporte"),
        system_prompt=PROMPT_SOPORTE_LOOP,
        tools=list(herramientas),
        plugins=[AgentSkills(skills=str(CARPETA_SKILLS)), *plugins],
        callback_handler=None,
    )
    _contar_llamadas(soporte, contador)
    return soporte


def version_c(backend: Backend, modelo: FabricaModelo, contador: dict, plugins: tuple = ()) -> Agent:
    return version_b(backend, modelo, contador, plugins, pedido_muestra_prevision=False)


VERSIONES = {"A": version_a, "B": version_b, "C": version_c}
