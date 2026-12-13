"""Módulo 10, laboratorio: conversación con app.py y cambio de proceso a mitad de la conversación.

1. inicia app.py y espera a /ping;
2. turno 1 en la sesión "cliente-marina";
3. detiene el servidor e inicia otro proceso;
4. turno 2 en la misma sesión, que depende del turno 1 ("¿y el envío de él?");
5. la misma pregunta en una sesión nueva, que no tiene el turno 1;
6. una pregunta que supera el límite de turnos de la solicitud y luego un "continue".

    python -m modulo_10.cliente
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
URL = "http://127.0.0.1:8080"
CABECERA_SESION = "X-Amzn-Bedrock-AgentCore-Runtime-Session-Id"


def iniciar() -> subprocess.Popen:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONWARNINGS": "ignore"}
    servidor = subprocess.Popen([sys.executable, "-m", "modulo_10.app"], cwd=AQUI.parent, env=env,
                                stdout=open(AQUI / "salida" / "servidor.log", "a", encoding="utf-8"),
                                stderr=subprocess.STDOUT)
    for _ in range(60):
        try:
            with urllib.request.urlopen(f"{URL}/ping", timeout=1) as r:
                print(f"servidor activo (proceso {servidor.pid}): /ping -> {json.loads(r.read())}")
                return servidor
        except OSError:
            time.sleep(0.5)
    servidor.kill()
    sys.exit("el servidor no respondió a /ping")


def preguntar(sesion: str, prompt: str) -> dict:
    pedido = urllib.request.Request(f"{URL}/invocations", data=json.dumps({"prompt": prompt}).encode(),
                                    headers={"Content-Type": "application/json", CABECERA_SESION: sesion})
    with urllib.request.urlopen(pedido, timeout=180) as r:
        respuesta = json.loads(r.read())
    print(f"\n[{sesion}] > {prompt}\n  {respuesta.get('respuesta', respuesta)[:220]}")
    print(f"  proceso={respuesta.get('proceso')} llamadas={respuesta.get('llamadas')} "
          f"entrada={respuesta.get('tokens_entrada')} salida={respuesta.get('tokens_salida')} "
          f"costo=US$ {respuesta.get('costo_usd')} {respuesta.get('segundos')} s stop={respuesta.get('stop_reason')}")
    return respuesta


if __name__ == "__main__":
    import shutil
    (AQUI / "salida").mkdir(exist_ok=True)
    shutil.rmtree(AQUI / "salida" / "sesiones_app", ignore_errors=True)
    servidor = iniciar()
    try:
        preguntar("cliente-marina", "¿Cuándo llega mi pedido PED-1002?")
        servidor.kill()
        servidor.wait()
        print(f"\nservidor {servidor.pid} detenido")
        servidor = iniciar()
        preguntar("cliente-marina", "¿Y cuánto pagué de envío por él?")
        preguntar("cliente-nuevo", "¿Y cuánto pagué de envío por él?")
        preguntar("cliente-rafael", "Dame el plazo, la situación, el envío y si se puede reprogramar para 22/12 "
                                    "cada uno de estos pedidos: PED-1001, PED-1002, PED-1003 y PED-1004. "
                                    "Consulta un pedido a la vez.")
        preguntar("cliente-rafael", "continue")
    finally:
        servidor.kill()
