"""Módulo 5: el equipo de respuesta a incidentes, como un Swarm de cuatro especialistas.

    triaje · analista_logs · analista_banco · comunicacion

No hay coordinador ni aristas: quien tiene el turno decide a quién pasarle el turno, con la herramienta
handoff_to_agent que el Swarm les proporciona a cada agente. Lo que cada agente sabe de los demás es el nombre y la
descripción: las descripciones son el mecanismo de enrutamiento.

El especialista de comunicación lee las instrucciones de SKILL.md de la skill comunicacion-de-incidente,
el mismo archivo que usa un agente fuera del Swarm en el ejercicio de Interoperable Context.
"""

from strands import Agent, tool
from strands.multiagent import Swarm
from strands.types.tools import ToolContext

from comun.modelos import crear_modelo
from modulo_4.incidente import leer_alerta, deploys_listar, logs_buscar, metricas_consultar, runbook_leer
from modulo_5 import status

TAREA = (
    "Investiga el incidente INC-4127 y publica la nota para los clientes en la página de estado. "
    "Al final, responde al equipo con la severidad según el runbook, la causa raíz con las evidencias y la primera acción."
)

PASAR_TURNO = (
    " Cuando necesites a otro especialista, pásale el turno con handoff_to_agent y pon tus hallazgos, "
    "breves, en el campo context. No pases el turno sin un motivo nuevo."
)

PROMPTS = {
    "triaje": "Haces la clasificación inicial de incidentes. Lee la alerta y el runbook, define la severidad, "
    "revisa los cambios recientes y pasa la investigación a quien sea necesario." + PASAR_TURNO,
    "analista_logs": "Analizas logs de producción. Encuentra los errores que comenzaron junto con el síntoma, "
    "el servicio de origen y el mensaje exacto. Separa la causa de la consecuencia." + PASAR_TURNO,
    "analista_banco": "Eres DBA. Investiga la base de datos y las conexiones de los servicios: conexiones en uso, "
    "límites del pool y CPU de la base de datos. Di si el problema está en la base de datos o en el cliente de la base de datos." + PASAR_TURNO,
    "comunicacion": status.instrucciones_de_skill()
    + "\n\nEn el Swarm, eres el último: después de publicar la nota, responde al equipo, en lenguaje técnico, con la "
    "severidad tal como la nombra el runbook (SEV1, SEV2 o SEV3), la causa raíz con el mecanismo técnico de la falla y "
    "las evidencias, y la primera acción, extraídas del contexto compartido. No pases el turno.",
}

DESCRIPCIONES = {
    "triaje": "Punto de entrada: lee la alerta y el runbook, define la severidad y enumera los cambios recientes.",
    "analista_logs": "Busca en los logs los errores que comenzaron con el síntoma y el servicio de origen correspondiente.",
    "analista_banco": "Investiga la base de datos: conexiones en uso, límites del pool y carga de la base de datos.",
    "comunicacion": "Escribe y publica la nota para los clientes en la página de estado y cierra la respuesta al equipo. "
    "Llámalo al final, cuando la causa esté clara.",
}

# Para el paso del laboratorio que muestra el efecto de las descripciones deficientes.
DESCRIPCIONES_VACANTES = {nombre: "Ayuda con incidentes." for nombre in DESCRIPCIONES}


@tool(context=True)
def status_publicar(incidente: str, texto: str, tool_context: ToolContext) -> str:
    """Publica una nota en la página de estado del incidente, que leen los clientes.

    Antes de publicar, solicita la aprobación de una persona del equipo. Si se rechaza, la respuesta indica el motivo.

    Args:
        incidente: Identificador del incidente, como "INC-4127".
        texto: La nota, tal como la leerán los clientes.
    """
    # invocation_state es el estado compartido que no se envía al modelo: proviene de quien llamó al Swarm.
    if not tool_context.invocation_state.get("aprobacion_automatica"):
        respuesta = tool_context.interrupt("aprobar_nota", reason={"incidente": incidente, "texto": texto})
        if str(respuesta).strip().lower() not in {"s", "sí", "si", "aprobado", "ok"}:
            return f"Publicación rechazada por el equipo: {respuesta}. Ajusta la nota e inténtalo de nuevo."
    return status.publicar(incidente, texto)


HERRAMIENTAS = {
    "triaje": [leer_alerta, runbook_leer, deploys_listar],
    "analista_logs": [logs_buscar],
    "analista_banco": [metricas_consultar],
    "comunicacion": [status_publicar],
}


def crear_agentes(
    prompts: dict | None = None, descripciones: dict | None = None, herramientas: dict | None = None
) -> list[Agent]:
    """Crea los cuatro agentes. Los argumentos reemplazan el prompt, la descripción o las herramientas de quien se indique."""
    prompts = {**PROMPTS, **(prompts or {})}
    descripciones = descripciones or DESCRIPCIONES
    herramientas = {**HERRAMIENTAS, **(herramientas or {})}
    return [
        Agent(
            name=nombre,
            description=descripciones[nombre],
            model=crear_modelo(),
            system_prompt=prompts[nombre],
            tools=herramientas[nombre],
            callback_handler=None,
        )
        for nombre in PROMPTS
    ]


def crear_swarm(agentes: list[Agent], **limites) -> Swarm:
    """Construye el Swarm con la clasificación inicial como entrada. Los límites predeterminados son los de Strands, más estrictos en cuanto al tiempo."""
    configuracion = {"max_handoffs": 20, "max_iterations": 20, "execution_timeout": 600, "node_timeout": 300}
    configuracion.update(limites)
    return Swarm(agentes, entry_point=agentes[0], **configuracion)
