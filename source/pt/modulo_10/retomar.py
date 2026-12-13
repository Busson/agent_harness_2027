"""Módulo 10, exercício: derrubar o processo do agente no meio de uma tarefa e retomar.

A tarefa: avisar os clientes de três pedidos sobre o prazo atual de entrega, um aviso
por pedido, gravados numa caixa de saída (saida/caixa_de_saida.jsonl). O processo cai
com os._exit(1), sem limpeza, no segundo aviso. Um processo novo, com a mesma sessão
(FileSessionManager), chama agente() sem prompt e continua de onde parou.

Dois pontos de queda:
- antes: o processo cai antes de gravar o aviso. Retomar reexecuta a chamada pendente e
  nada se perde nem se repete;
- depois: o aviso foi gravado, mas o processo cai antes de devolver o resultado ao agente.
  A sessão não sabe que o aviso saiu, e retomar manda de novo: o cliente recebe dois.

Com --idempotente, enviar_aviso usa o id da chamada (toolUseId) como chave e não grava
duas vezes o mesmo aviso. A chamada reexecutada tem o mesmo id da que caiu.

    python -m modulo_10.retomar --cair antes
    python -m modulo_10.retomar --cair depois
    python -m modulo_10.retomar --cair depois --idempotente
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
SAIDA = AQUI / "saida"
CAIXA = SAIDA / "caixa_de_saida.jsonl"
SESSOES = SAIDA / "sessoes"

PEDIDO = ("Avise os clientes dos pedidos PED-1001, PED-1002 e PED-1003 sobre o prazo atual de "
          "entrega. Para cada pedido, consulte o frete e mande um aviso com enviar_aviso, um pedido "
          "por vez. No fim, diga quantos avisos enviou.")


def filho(args) -> None:
    """Roda dentro do processo que pode cair."""
    sys.path.insert(0, str(AQUI.parent))
    from strands import tool
    from strands.session import FileSessionManager
    from strands.tools.executors import SequentialToolExecutor

    from modulo_10.agente import criar_agente, uso

    @tool(context=True)
    def enviar_aviso(pedido_id: str, mensagem: str, tool_context) -> str:
        """Envia um aviso ao cliente do pedido.

        Args:
            pedido_id: Código do pedido.
            mensagem: Texto do aviso, curto.
        """
        chave = tool_context.tool_use["toolUseId"]
        enviados = [json.loads(l) for l in CAIXA.read_text(encoding="utf-8").splitlines()] if CAIXA.exists() else []
        if args.idempotente and any(e["chave"] == chave for e in enviados):
            return f"Aviso do {pedido_id} já tinha sido enviado (chave {chave[-8:]})."
        n = len(enviados) + 1
        if args.cair == "antes" and n == 2 and not args.retomando:
            print(f"  [processo {os.getpid()}] caiu antes de enviar o aviso do {pedido_id}", flush=True)
            os._exit(1)
        with CAIXA.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"chave": chave, "pedido_id": pedido_id, "mensagem": mensagem,
                                "processo": os.getpid()}, ensure_ascii=False) + "\n")
        if args.cair == "depois" and n == 2 and not args.retomando:
            print(f"  [processo {os.getpid()}] enviou o aviso do {pedido_id} e caiu antes de responder", flush=True)
            os._exit(1)
        return f"Aviso do {pedido_id} enviado."

    sessao = FileSessionManager(session_id="avisos", storage_dir=str(SESSOES))
    agente = criar_agente(session_manager=sessao, ferramentas_extras=[enviar_aviso])
    agente.tool_executor = SequentialToolExecutor()
    if args.retomando:
        ultima = agente.messages[-1]
        pendentes = [c["toolUse"]["name"] for c in ultima["content"] if "toolUse" in c]
        print(f"  [processo {os.getpid()}] sessão restaurada: {len(agente.messages)} mensagens, "
              f"última do {ultima['role']}, chamadas pendentes: {pendentes}", flush=True)
        resultado = agente()  # sem prompt: continua do histórico, executando o que ficou pendente
    else:
        resultado = agente(PEDIDO)
    print(f"  [processo {os.getpid()}] {str(resultado).strip()[:160]}")
    print(f"  [processo {os.getpid()}] {uso(resultado)}", flush=True)


def rodar(cair: str, idempotente: bool) -> None:
    import shutil
    shutil.rmtree(SESSOES / "session_avisos", ignore_errors=True)
    CAIXA.unlink(missing_ok=True)
    SAIDA.mkdir(exist_ok=True)
    base = [sys.executable, "-m", "modulo_10.retomar", "--filho", "--cair", cair]
    if idempotente:
        base.append("--idempotente")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONWARNINGS": "ignore"}
    inicio = time.perf_counter()
    primeiro = subprocess.run(base, cwd=AQUI.parent, env=env)
    print(f"1º processo terminou com código {primeiro.returncode}")
    segundo = subprocess.run([*base, "--retomando"], cwd=AQUI.parent, env=env)
    print(f"2º processo terminou com código {segundo.returncode} ({time.perf_counter() - inicio:.1f} s no total)")
    avisos = [json.loads(l) for l in CAIXA.read_text(encoding="utf-8").splitlines()]
    pedidos = [a["pedido_id"] for a in avisos]
    print(f"\nCaixa de saída: {len(avisos)} avisos -> {pedidos}")
    repetidos = sorted({p for p in pedidos if pedidos.count(p) > 1})
    print(f"Repetidos: {repetidos or 'nenhum'}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cair", choices=["antes", "depois"], default="antes")
    p.add_argument("--idempotente", action="store_true")
    p.add_argument("--filho", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--retomando", action="store_true", help=argparse.SUPPRESS)
    a = p.parse_args()
    filho(a) if a.filho else rodar(a.cair, a.idempotente)
