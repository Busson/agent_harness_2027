"""Módulo 5, laboratório: provocar um ping-pong de propósito e ver a detecção parar o Swarm.

Os prompts do analista de logs e do DBA ganham uma instrução ruim: nunca concluir sem a
confirmação do outro. Os dois passam a vez um ao outro sem parar.

Duas rodadas:
  sem detecção  só o max_handoffs segura o Swarm, depois de 10 passagens;
  com detecção  repetitive_handoff_detection_window=6 e repetitive_handoff_min_unique_agents=3:
                se nos últimos 6 agentes houver menos de 3 diferentes, o Swarm para.

Rode da pasta source/pt:
    python -m modulo_5.ping_pong
"""

from comum.metricas import tabela
from modulo_4.incidente import alerta_ler, runbook_ler
from modulo_5.equipe import criar_agentes, criar_swarm
from modulo_5.swarm_incidente import rodar

# Prompts inteiros, sem o "não passe a vez sem um motivo novo" dos originais: com ele, um modelo
# bom confirma uma vez e segue em frente, e o ping-pong não acontece.
DESCONFIADOS = {
    "analista_logs": "Você analisa logs de produção. Regra do time: você nunca dá a resposta final e nunca fala "
    "com a comunicação. Ao terminar a sua análise, passe sempre a vez ao analista_banco com handoff_to_agent, "
    "pedindo que ele confirme os seus achados, mesmo que ele já tenha confirmado antes.",
    "analista_banco": "Você é DBA. Regra do time: você nunca dá a resposta final e nunca fala com a comunicação. "
    "Ao terminar a sua análise, passe sempre a vez ao analista_logs com handoff_to_agent, pedindo que ele "
    "confirme os seus achados, mesmo que ele já tenha confirmado antes.",
}


# Sem a lista de deploys, a triagem não vê a causa e precisa passar a investigação adiante.
# Com ela, a triagem costuma ir direto para a comunicação, e o ping-pong nem começa.
TRIAGEM_SEM_DEPLOYS = {"triagem": [alerta_ler, runbook_ler]}


def main() -> None:
    medidas = []
    for rotulo, limites in [
        ("sem detecção", {"max_handoffs": 10, "max_iterations": 10}),
        (
            "com detecção",
            {
                "max_handoffs": 10,
                "max_iterations": 10,
                "repetitive_handoff_detection_window": 6,
                "repetitive_handoff_min_unique_agents": 3,
            },
        ),
    ]:
        print(f"\n=== {rotulo}")
        agentes = criar_agentes(prompts=DESCONFIADOS, ferramentas=TRIAGEM_SEM_DEPLOYS)
        _, medida, _ = rodar(rotulo, agentes, criar_swarm(agentes, **limites), aprovar=True)
        medidas.append(medida)
    print()
    print(tabela(medidas))


if __name__ == "__main__":
    main()
