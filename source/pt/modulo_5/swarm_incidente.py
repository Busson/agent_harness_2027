"""Módulo 5: o Swarm de resposta a incidente, acompanhado ao vivo.

O script usa stream_async para mostrar cada passagem de vez (evento multiagent_handoff) com a
mensagem que o agente deixou para o próximo. Quando o especialista de comunicação vai publicar
a nota, a ferramenta pede aprovação com um interrupt: o Swarm para com status INTERRUPTED, você
responde no terminal, e ele continua de onde parou.

No fim, mostra o status, o caminho (node_history), o contexto compartilhado, os tokens e, se o
Swarm parou por um limite, qual foi.

Rode da pasta source/pt:
    python -m modulo_5.swarm_incidente            # você aprova a nota no terminal
    python -m modulo_5.swarm_incidente --aprovar  # aprova sozinho
    python -m modulo_5.swarm_incidente --vagas    # com descrições vagas dos agentes
"""

import argparse
import asyncio
import json
import logging

from strands.multiagent.base import Status

from comum.metricas import ContadorDeChamadas, Cronometro
from modulo_4.incidente import acerto
from modulo_5.equipe import DESCRICOES_VAGAS, TAREFA, criar_agentes, criar_swarm


class MotivoDaParada(logging.Handler):
    """O Swarm registra em log, em nível DEBUG, por que parou; este handler guarda a mensagem."""

    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.motivo: str | None = None

    def emit(self, registro: logging.LogRecord) -> None:
        mensagem = registro.getMessage()
        if "stopping execution" in mensagem:
            self.motivo = mensagem.split("reason=<", 1)[-1].split(">", 1)[0]


def ouvir_motivo() -> MotivoDaParada:
    handler = MotivoDaParada()
    logger = logging.getLogger("strands.multiagent.swarm")
    logger.setLevel(logging.DEBUG)
    logger.addHandler(handler)
    logger.propagate = False
    return handler


async def acompanhar(enxame, entrada, estado: dict):
    """Roda (ou retoma) o Swarm, imprime as passagens de vez e devolve o resultado."""
    resultado = None
    async for evento in enxame.stream_async(entrada, invocation_state=estado):
        tipo = evento.get("type")
        if tipo == "multiagent_node_start":
            print(f"→ {evento['node_id']} começou")
        elif tipo == "multiagent_handoff":
            mensagem = evento.get("message", "")
            print(f"  passou a vez: {evento['from_node_ids'][0]} → {evento['to_node_ids'][0]}: {mensagem[:160]}")
        elif tipo == "multiagent_result":
            resultado = evento["result"]
    return resultado


def responder_interrupts(resultado, aprovar: bool) -> list[dict]:
    respostas = []
    for interrupcao in resultado.interrupts:
        print(f"\n[aprovação pedida: {interrupcao.name}]")
        print(json.dumps(interrupcao.reason, ensure_ascii=False, indent=2))
        resposta = "sim" if aprovar else input("Publicar? (sim, ou diga o que mudar) ").strip()
        respostas.append({"interruptResponse": {"interruptId": interrupcao.id, "response": resposta}})
    return respostas


def rodar(rotulo: str, agentes, enxame, aprovar: bool, estado: dict | None = None):
    """Roda até o fim, respondendo aos interrupts. Devolve (texto final, medida, resultado)."""
    estado = estado or {"aprovacao_automatica": False}
    motivo = ouvir_motivo()
    contador = ContadorDeChamadas(agentes)  # cada retomada devolve um resultado só com a parte dela
    entrada = TAREFA
    with Cronometro() as tempo:
        while True:
            resultado = asyncio.run(acompanhar(enxame, entrada, estado))
            contador.somar(resultado)
            if resultado.status != Status.INTERRUPTED:
                break
            entrada = responder_interrupts(resultado, aprovar)
    caminho = [no.node_id for no in resultado.node_history]
    ultimo = caminho[-1] if caminho else None
    texto = str(resultado.results[ultimo].result) if ultimo in resultado.results else ""
    print(f"\nstatus: {resultado.status.value}" + (f" | parou por: {motivo.motivo}" if motivo.motivo else ""))
    print("caminho:", " → ".join(caminho))
    print("contexto compartilhado:", json.dumps(enxame.shared_context.context, ensure_ascii=False)[:600])
    return texto, contador.medida(rotulo, tempo.segundos), resultado


def main() -> None:
    argumentos = argparse.ArgumentParser()
    argumentos.add_argument("--aprovar", action="store_true", help="aprova a nota sem perguntar")
    argumentos.add_argument("--vagas", action="store_true", help="usa descrições vagas para os agentes")
    opcoes = argumentos.parse_args()

    agentes = criar_agentes(descricoes=DESCRICOES_VAGAS if opcoes.vagas else None)
    enxame = criar_swarm(agentes)
    texto, medida, _ = rodar("swarm", agentes, enxame, opcoes.aprovar)
    print(f"\n{texto}\n\nacerto: {acerto(texto)}")
    print(medida.linha())


if __name__ == "__main__":
    main()
