"""Módulo 5, laboratorio: provocar un ping-pong a propósito y ver cómo la detección detiene el Swarm.

Los prompts del analista de logs y del DBA reciben una instrucción incorrecta: nunca concluir sin la
confirmación del otro. Ambos se pasan el turno uno al otro sin detener.

Dos rondas:
  sin detección  solo max_handoffs detiene el Swarm, después de 10 pases;
  con detección  repetitive_handoff_detection_window=6 y repetitive_handoff_min_unique_agents=3:
                si entre los últimos 6 agentes hay menos de 3 diferentes, el Swarm se detiene.

Ejecuta desde la carpeta source/es:
    python -m modulo_5.ping_pong
"""

from comun.metricas import tabla
from modulo_4.incidente import leer_alerta, runbook_leer
from modulo_5.equipo import crear_agentes, crear_swarm
from modulo_5.swarm_incidente import ejecutar

# Prompts completos, sin el "no pases el turno sin un motivo nuevo" de los originales: con él, un modelo
# bueno confirma una vez y sigue adelante, y el ping-pong no ocurre.
DESCONFIADOS = {
    "analista_logs": "Analizas logs de producción. Regla del equipo: nunca das la respuesta final y nunca hablas "
    "con comunicación. Al terminar tu análisis, pasa siempre el turno al analista_banco con handoff_to_agent, "
    "pidiéndole que confirme tus hallazgos, aunque ya los haya confirmado antes.",
    "analista_banco": "Eres DBA. Regla del equipo: nunca das la respuesta final y nunca hablas con comunicación. "
    "Al terminar tu análisis, pasa siempre el turno al analista_logs con handoff_to_agent, pidiéndole que "
    "confirme tus hallazgos, aunque ya los haya confirmado antes.",
}


# Sin la lista de despliegues, la triaje no ve la causa y necesita pasar la investigación adelante.
# Con ella, la triaje suele ir directamente a comunicación, y el ping-pong ni siquiera comienza.
TRIAGE_WITHOUT_DEPLOYS = {"triaje": [leer_alerta, runbook_leer]}


def main() -> None:
    medidas = []
    for rotulo, limites in [
        ("sin detección", {"max_handoffs": 10, "max_iterations": 10}),
        (
            "con detección",
            {
                "max_handoffs": 10,
                "max_iterations": 10,
                "repetitive_handoff_detection_window": 6,
                "repetitive_handoff_min_unique_agents": 3,
            },
        ),
    ]:
        print(f"\n=== {rotulo}")
        agentes = crear_agentes(prompts=DESCONFIADOS, herramientas=TRIAGE_WITHOUT_DEPLOYS)
        _, medida, _ = ejecutar(rotulo, agentes, crear_swarm(agentes, **limites), aprobar=True)
        medidas.append(medida)
    print()
    print(tabla(medidas))


if __name__ == "__main__":
    main()
