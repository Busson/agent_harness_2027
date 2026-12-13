"""Módulo 10, laboratório: conversa com o app.py e troca o processo no meio da conversa.

1. sobe o app.py e espera o /ping;
2. turno 1 na sessão "cliente-marina";
3. derruba o servidor e sobe outro processo;
4. turno 2 na mesma sessão, que depende do turno 1 ("e o frete dele?");
5. a mesma pergunta numa sessão nova, que não tem o turno 1;
6. uma pergunta que estoura o limite de turnos da requisição, e um "continue" depois.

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
CABECALHO_SESSAO = "X-Amzn-Bedrock-AgentCore-Runtime-Session-Id"


def subir() -> subprocess.Popen:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONWARNINGS": "ignore"}
    servidor = subprocess.Popen([sys.executable, "-m", "modulo_10.app"], cwd=AQUI.parent, env=env,
                                stdout=open(AQUI / "saida" / "servidor.log", "a", encoding="utf-8"),
                                stderr=subprocess.STDOUT)
    for _ in range(60):
        try:
            with urllib.request.urlopen(f"{URL}/ping", timeout=1) as r:
                print(f"servidor no ar (processo {servidor.pid}): /ping -> {json.loads(r.read())}")
                return servidor
        except OSError:
            time.sleep(0.5)
    servidor.kill()
    sys.exit("o servidor não respondeu ao /ping")


def perguntar(sessao: str, prompt: str) -> dict:
    pedido = urllib.request.Request(f"{URL}/invocations", data=json.dumps({"prompt": prompt}).encode(),
                                    headers={"Content-Type": "application/json", CABECALHO_SESSAO: sessao})
    with urllib.request.urlopen(pedido, timeout=180) as r:
        resposta = json.loads(r.read())
    print(f"\n[{sessao}] > {prompt}\n  {resposta.get('resposta', resposta)[:220]}")
    print(f"  processo={resposta.get('processo')} chamadas={resposta.get('chamadas')} "
          f"entrada={resposta.get('tokens_entrada')} saída={resposta.get('tokens_saida')} "
          f"custo=US$ {resposta.get('custo_usd')} {resposta.get('segundos')} s stop={resposta.get('stop_reason')}")
    return resposta


if __name__ == "__main__":
    import shutil
    (AQUI / "saida").mkdir(exist_ok=True)
    shutil.rmtree(AQUI / "saida" / "sessoes_app", ignore_errors=True)
    servidor = subir()
    try:
        perguntar("cliente-marina", "Quando chega o meu pedido PED-1002?")
        servidor.kill()
        servidor.wait()
        print(f"\nservidor {servidor.pid} derrubado")
        servidor = subir()
        perguntar("cliente-marina", "E quanto eu paguei de frete nele?")
        perguntar("cliente-novo", "E quanto eu paguei de frete nele?")
        perguntar("cliente-rafael", "Me dê prazo, situação, frete e se dá para reagendar para 22/12 "
                                    "cada um destes pedidos: PED-1001, PED-1002, PED-1003 e PED-1004. "
                                    "Consulte um pedido por vez.")
        perguntar("cliente-rafael", "continue")
    finally:
        servidor.kill()
