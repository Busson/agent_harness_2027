"""Módulo 5: el Swarm de respuesta a incidentes, acompañado en vivo.

El script usa stream_async para mostrar cada transferencia de turno (evento multiagent_handoff) con el
mensaje que el agente dejó para el siguiente. Cuando el especialista en comunicación va a publicar
la nota, la herramienta solicita aprobación con un interrupt: el Swarm se detiene con el estado INTERRUPTED,
tú respondes en la terminal y continúa desde donde se detuvo.

Al final, muestra el estado, la ruta (node_history), el contexto compartido, los tokens y, si el
Swarm se detuvo por un límite, cuál fue.

Ejecútalo desde la carpeta source/es:
    python -m modulo_5.swarm_incidente            # apruebas la nota en la terminal
    python -m modulo_5.swarm_incidente --aprobar  # aprueba automáticamente
    python -m modulo_5.swarm_incidente --vagas    # con descripciones vagas de los agentes
"""

import argparse
import asyncio
import json
import logging

from strands.multiagent.base import Status

from comun.metricas import ContadorDeLlamadas, Cronometro
from modulo_4.incidente import acierto
from modulo_5.equipo import DESCRIPCIONES_VACANTES, TAREA, crear_agentes, crear_swarm


class MotivoDeLaParada(logging.Handler):
    """El Swarm registra en el log, en nivel DEBUG, por qué se detuvo; este handler guarda el mensaje."""

    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.motivo: str | None = None

    def emit(self, registro: logging.LogRecord) -> None:
        mensaje = registro.getMessage()
        if "stopping execution" in mensaje:
            self.motivo = mensaje.split("reason=<", 1)[-1].split(">", 1)[0]


def escuchar_motivo() -> MotivoDeLaParada:
    handler = MotivoDeLaParada()
    logger = logging.getLogger("strands.multiagent.swarm")
    logger.setLevel(logging.DEBUG)
    logger.addHandler(handler)
    logger.propagate = False
    return handler


async def seguir(enjambre, entrada, estado: dict):
    """Ejecuta (o retoma) el Swarm, imprime las transferencias de turno y devuelve el resultado."""
    resultado = None
    async for evento in enjambre.stream_async(entrada, invocation_state=estado):
        tipo = evento.get("type")
        if tipo == "multiagent_node_start":
            print(f"→ {evento['node_id']} comenzó")
        elif tipo == "multiagent_handoff":
            mensaje = evento.get("message", "")
            print(f"  transfirió el turno: {evento['from_node_ids'][0]} → {evento['to_node_ids'][0]}: {mensaje[:160]}")
        elif tipo == "multiagent_result":
            resultado = evento["result"]
    return resultado


def responder_interrupts(resultado, aprobar: bool) -> list[dict]:
    respuestas = []
    for interrupcion in resultado.interrupts:
        print(f"\n[aprobación solicitada: {interrupcion.name}]")
        print(json.dumps(interrupcion.reason, ensure_ascii=False, indent=2))
        respuesta = "sí" if aprobar else input("¿Publicar? (sí, o indica qué cambiar) ").strip()
        respuestas.append({"interruptResponse": {"interruptId": interrupcion.id, "response": respuesta}})
    return respuestas


def ejecutar(rotulo: str, agentes, enjambre, aprobar: bool, estado: dict | None = None):
    """Ejecuta hasta el final y responde a los interrupts. Devuelve (texto final, medida, resultado)."""
    estado = estado or {"aprobacion_automatica": False}
    motivo = escuchar_motivo()
    contador = ContadorDeLlamadas(agentes)  # cada reanudación devuelve un resultado solo con su parte
    entrada = TAREA
    with Cronometro() as tiempo:
        while True:
            resultado = asyncio.run(seguir(enjambre, entrada, estado))
            contador.sumar(resultado)
            if resultado.status != Status.INTERRUPTED:
                break
            entrada = responder_interrupts(resultado, aprobar)
    camino = [nodo.node_id for nodo in resultado.node_history]
    ultimo = camino[-1] if camino else None
    texto = str(resultado.results[ultimo].result) if ultimo in resultado.results else ""
    print(f"\nestado: {resultado.status.value}" + (f" | se detuvo por: {motivo.motivo}" if motivo.motivo else ""))
    print("ruta:", " → ".join(camino))
    print("contexto compartido:", json.dumps(enjambre.shared_context.context, ensure_ascii=False)[:600])
    return texto, contador.medida(rotulo, tiempo.segundos), resultado


def main() -> None:
    argumentos = argparse.ArgumentParser()
    argumentos.add_argument("--aprobar", action="store_true", help="aprueba la nota sin preguntar")
    argumentos.add_argument("--vagas", action="store_true", help="usa descripciones vagas para los agentes")
    opciones = argumentos.parse_args()

    agentes = crear_agentes(descripciones=DESCRIPCIONES_VACANTES if opciones.vagas else None)
    enjambre = crear_swarm(agentes)
    texto, medida, _ = ejecutar("swarm", agentes, enjambre, opciones.aprobar)
    print(f"\n{texto}\n\nacierto: {acierto(texto)}")
    print(medida.linea())


if __name__ == "__main__":
    main()
