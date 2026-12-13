"""Módulo 10, ejercicio: detener el proceso del agente en medio de una tarea y reanudarla.

La tarea: avisar a los clientes de tres pedidos sobre el plazo actual de entrega, un aviso
por pedido, guardados en una bandeja de salida (salida/bandeja_de_salida.jsonl). El proceso cae
con os._exit(1), sin limpieza, en el segundo aviso. Un proceso nuevo, con la misma sesión
(FileSessionManager), llama a agente() sin prompt y continúa desde donde se detuvo.

Dos puntos de caída:
- antes: el proceso cae antes de guardar el aviso. Reanudar vuelve a ejecutar la llamada pendiente y
  no se pierde ni se repite nada;
- después: el aviso se guardó, pero el proceso cae antes de devolver el resultado al agente.
  La sesión no sabe que el aviso salió y, al reanudar, lo envía de nuevo: el cliente recibe dos.

Con --idempotente, enviar_aviso usa el id de la llamada (toolUseId) como clave y no guarda
dos veces el mismo aviso. La llamada reejecutada tiene el mismo id que la que falló.

    python -m modulo_10.reanudar --caer antes
    python -m modulo_10.reanudar --caer despues
    python -m modulo_10.reanudar --caer despues --idempotente
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SALIDA = AQUI / "salida"
CAJA = SALIDA / "bandeja_de_salida.jsonl"
SESIONES = SALIDA / "sesiones"

PEDIDO = ("Avisa a los clientes de los pedidos PED-1001, PED-1002 y PED-1003 sobre el plazo actual de "
          "entrega. Para cada pedido, consulta el envío y manda un aviso con enviar_aviso, un pedido "
          "a la vez. Al final, di cuántos avisos enviaste.")


def hijo(args) -> None:
    """Se ejecuta dentro del proceso que puede fallar."""
    sys.path.insert(0, str(AQUI.parent))
    from strands import tool
    from strands.session import FileSessionManager
    from strands.tools.executors import SequentialToolExecutor

    from modulo_10.agente import crear_agente, uso

    @tool(context=True)
    def enviar_aviso(pedido_id: str, mensaje: str, tool_context) -> str:
        """Envía un aviso al cliente del pedido.

        Args:
            pedido_id: Código del pedido.
            mensaje: Texto breve del aviso.
        """
        clave = tool_context.tool_use["toolUseId"]
        enviados = [json.loads(l) for l in CAJA.read_text(encoding="utf-8").splitlines()] if CAJA.exists() else []
        if args.idempotente and any(e["clave"] == clave for e in enviados):
            return f"El aviso del {pedido_id} ya se había enviado (clave {clave[-8:]})."
        n = len(enviados) + 1
        if args.caer == "antes" and n == 2 and not args.retomando:
            print(f"  [proceso {os.getpid()}] cayó antes de enviar el aviso del {pedido_id}", flush=True)
            os._exit(1)
        with CAJA.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"clave": clave, "pedido_id": pedido_id, "mensaje": mensaje,
                                "proceso": os.getpid()}, ensure_ascii=False) + "\n")
        if args.caer == "despues" and n == 2 and not args.retomando:
            print(f"  [proceso {os.getpid()}] envió el aviso del {pedido_id} y cayó antes de responder", flush=True)
            os._exit(1)
        return f"Aviso del {pedido_id} enviado."

    sesion = FileSessionManager(session_id="avisos", storage_dir=str(SESIONES))
    agente = crear_agente(session_manager=sesion, herramientas_extra=[enviar_aviso])
    agente.tool_executor = SequentialToolExecutor()
    if args.retomando:
        ultima = agente.messages[-1]
        pendientes = [c["toolUse"]["name"] for c in ultima["content"] if "toolUse" in c]
        print(f"  [proceso {os.getpid()}] sesión restaurada: {len(agente.messages)} mensajes, "
              f"último del {ultima['role']}, llamadas pendientes: {pendientes}", flush=True)
        resultado = agente()  # sin prompt: continúa desde el historial, ejecutando lo que quedó pendiente
    else:
        resultado = agente(PEDIDO)
    print(f"  [proceso {os.getpid()}] {str(resultado).strip()[:160]}")
    print(f"  [proceso {os.getpid()}] {uso(resultado)}", flush=True)


def ejecutar(caer: str, idempotente: bool) -> None:
    import shutil
    shutil.rmtree(SESIONES / "session_avisos", ignore_errors=True)
    CAJA.unlink(missing_ok=True)
    SALIDA.mkdir(exist_ok=True)
    base = [sys.executable, "-m", "modulo_10.reanudar", "--hijo", "--caer", caer]
    if idempotente:
        base.append("--idempotente")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONWARNINGS": "ignore"}
    inicio = time.perf_counter()
    primero = subprocess.run(base, cwd=AQUI.parent, env=env)
    print(f"1.er proceso terminó con código {primero.returncode}")
    segundo = subprocess.run([*base, "--retomando"], cwd=AQUI.parent, env=env)
    print(f"2.º proceso terminó con código {segundo.returncode} ({time.perf_counter() - inicio:.1f} s en total)")
    avisos = [json.loads(l) for l in CAJA.read_text(encoding="utf-8").splitlines()]
    pedidos = [a["pedido_id"] for a in avisos]
    print(f"\nBandeja de salida: {len(avisos)} avisos -> {pedidos}")
    repetidos = sorted({p for p in pedidos if pedidos.count(p) > 1})
    print(f"Repetidos: {repetidos or 'ninguno'}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--caer", choices=["antes", "despues"], default="antes")
    p.add_argument("--idempotente", action="store_true")
    p.add_argument("--hijo", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--retomando", action="store_true", help=argparse.SUPPRESS)
    a = p.parse_args()
    hijo(a) if a.hijo else ejecutar(a.caer, a.idempotente)
