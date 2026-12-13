"""Módulo 10, laboratorio: el agente como servicio, bajo el contrato de AgentCore Runtime.

BedrockAgentCoreApp levanta un servidor HTTP en el puerto 8080 con:
- POST /invocations: el cuerpo JSON va a la función @app.entrypoint;
- GET /ping: estado de salud del servicio.
El id de la sesión llega en el encabezado X-Amzn-Bedrock-AgentCore-Runtime-Session-Id.

El proceso no guarda el estado de la conversación: cada solicitud crea el agente, carga la
sesión del disco (FileSessionManager; en producción, S3SessionManager o la memoria de
AgentCore), responde y guarda. Si el proceso falla o es reemplazado por otro, la siguiente
solicitud de la misma sesión continúa desde donde se quedó.

Cada invocación registra una línea en salida/costos.jsonl y avisa en el log cuando supera el
límite de costo por invocación. El panel.py suma todo y alerta según el presupuesto diario.

    python -m modulo_10.app                       # localmente, en http://127.0.0.1:8080
    docker build -f modulo_10/Dockerfile -t soporte .   # a partir de source/ (no se ejecuta aquí)
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from strands.session import FileSessionManager

from modulo_10.agente import LIMITES, crear_agente, uso
from modulo_10.telemetria import SALIDA, activar_telemetria

from datos import Backend  # datos falsos del módulo 9, compartidos entre las solicitudes

ALERTA_POR_INVOCACION_USD = float(os.environ.get("ALERTA_POR_INVOCACION_USD", "0.004"))
SESIONES = Path(os.environ.get("CARPETA_SESIONES", SALIDA / "sesiones_app"))

log = logging.getLogger("soporte")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
activar_telemetria(SALIDA / "spans_app.jsonl")
backend = Backend()
app = BedrockAgentCoreApp()


@app.entrypoint
def invocar(payload: dict, context) -> dict:
    prompt = payload.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 2000:
        return {"error": "Envía {\"prompt\": \"...\"} con hasta 2000 caracteres."}
    sesion = context.session_id or "sin-sesión"
    agente = crear_agente(backend, session_manager=FileSessionManager(session_id=sesion, storage_dir=str(SESIONES)),
                          trace_attributes={"session.id": sesion})
    inicio = time.perf_counter()
    resultado = agente(prompt, limits=LIMITES)
    medida = {**uso(resultado), "segundos": round(time.perf_counter() - inicio, 2)}
    with (SALIDA / "costos.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"cuando": time.time(), "sesion": sesion, "proceso": os.getpid(), **medida}) + "\n")
    if medida["costo_usd"] > ALERTA_POR_INVOCACION_USD:
        log.warning("ALERTA_COSTO sesión=%s costo_usd=%.4f límite=%.4f", sesion, medida["costo_usd"],
                    ALERTA_POR_INVOCACION_USD)
    texto = str(resultado).strip()
    if resultado.stop_reason.startswith("limit_"):
        # Detenerse en el límite no genera una respuesta final: el último mensaje es de una herramienta. Sin esto,
        # el cliente recibía texto vacío. La sesión sigue siendo válida; "continue" retoma el trabajo.
        log.warning("LÍMITE sesión=%s stop_reason=%s", sesion, resultado.stop_reason)
        texto = ("Esta solicitud necesita más pasos de los que puedo realizar de una vez. "
                 "Responde \"continue\" para que siga desde donde me quedé, o haz una solicitud a la vez.")
    return {"respuesta": texto, "sesion": sesion, "proceso": os.getpid(), **medida}


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PUERTO", "8080")))
