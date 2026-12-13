"""Módulo 10, laboratório: o agente como serviço, no contrato do AgentCore Runtime.

BedrockAgentCoreApp sobe um servidor HTTP na porta 8080 com:
- POST /invocations: o corpo JSON vai para a função @app.entrypoint;
- GET /ping: saúde do serviço.
O id da sessão chega no cabeçalho X-Amzn-Bedrock-AgentCore-Runtime-Session-Id.

O processo não guarda estado de conversa: cada requisição cria o agente, carrega a
sessão do disco (FileSessionManager; em produção, S3SessionManager ou a memória do
AgentCore), responde e grava. Se o processo cair ou for trocado por outro, a próxima
requisição da mesma sessão continua de onde parou.

Cada invocação grava uma linha em saida/custos.jsonl e avisa no log quando passa do
limite de custo por invocação. O painel.py soma tudo e alerta pelo orçamento diário.

    python -m modulo_10.app                       # localmente, em http://127.0.0.1:8080
    docker build -f modulo_10/Dockerfile -t suporte .   # a partir de source/ (não executado aqui)
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from strands.session import FileSessionManager

from modulo_10.agente import LIMITES, criar_agente, uso
from modulo_10.telemetria import SAIDA, ligar_telemetria

from dados import Backend  # dados falsos do módulo 9, compartilhados entre as requisições

ALERTA_POR_INVOCACAO_USD = float(os.environ.get("ALERTA_POR_INVOCACAO_USD", "0.004"))
SESSOES = Path(os.environ.get("PASTA_SESSOES", SAIDA / "sessoes_app"))

log = logging.getLogger("suporte")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
ligar_telemetria(SAIDA / "spans_app.jsonl")
backend = Backend()
app = BedrockAgentCoreApp()


@app.entrypoint
def invocar(payload: dict, context) -> dict:
    prompt = payload.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 2000:
        return {"erro": "Mande {\"prompt\": \"...\"} com até 2000 caracteres."}
    sessao = context.session_id or "sem-sessao"
    agente = criar_agente(backend, session_manager=FileSessionManager(session_id=sessao, storage_dir=str(SESSOES)),
                          trace_attributes={"session.id": sessao})
    inicio = time.perf_counter()
    resultado = agente(prompt, limits=LIMITES)
    medida = {**uso(resultado), "segundos": round(time.perf_counter() - inicio, 2)}
    with (SAIDA / "custos.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"quando": time.time(), "sessao": sessao, "processo": os.getpid(), **medida}) + "\n")
    if medida["custo_usd"] > ALERTA_POR_INVOCACAO_USD:
        log.warning("ALERTA_CUSTO sessao=%s custo_usd=%.4f limite=%.4f", sessao, medida["custo_usd"],
                    ALERTA_POR_INVOCACAO_USD)
    texto = str(resultado).strip()
    if resultado.stop_reason.startswith("limit_"):
        # Parar no limite não gera resposta final: a última mensagem é de ferramenta. Sem isto,
        # o cliente recebia texto vazio. A sessão fica válida; "continue" retoma o trabalho.
        log.warning("LIMITE sessao=%s stop_reason=%s", sessao, resultado.stop_reason)
        texto = ("Esse pedido precisa de mais passos do que posso fazer de uma vez. "
                 "Responda \"continue\" para eu seguir de onde parei, ou pergunte um pedido por vez.")
    return {"resposta": texto, "sessao": sessao, "processo": os.getpid(), **medida}


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORTA", "8080")))
