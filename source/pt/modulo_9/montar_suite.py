"""Monta experimentos/regras.json e suporte.json a partir da suíte gerada, depois da revisão.

A revisão fica registrada aqui, e não num JSON editado à mão:
- dos 10 casos gerados, ficam 5. Saíram três quase iguais sobre o PED-1002, um que
  repetia outro do PED-1003 e um resumo de quatro pedidos que dizia a regra na
  própria pergunta ("considere apenas a da transportadora");
- as trajetórias geradas vieram em prosa ("Chamar consultar_frete(...) para obter...").
  Foram trocadas pelos eventos do registro de auditoria, que é o que a tarefa devolve;
- entram 5 casos escritos à mão para o que o gerador não cobriu: pergunta só de
  status (a regra do frete não se aplica), reagendar pedido entregue, pedido que não
  existe, pergunta sem código de pedido e prazo perguntado de forma indireta;
- o juiz gerado vinha sem modelo (seria o Bedrock). Os avaliadores passam a ser
  RegraFrete (determinístico), JuizSaida, com a rubrica gerada, e JuizTrajetoria;
- depois da primeira rodada pelo CLI, as rubricas ganharam as correções abaixo.
"""

from __future__ import annotations

import json
from pathlib import Path

from strands_evals import Case, Experiment

from juizes import JuizSaida, JuizTrajetoria, RegraFrete

AQUI = Path(__file__).resolve().parent
BRUTO = AQUI / "experimentos" / "gerado_bruto.json"
SUITE = AQUI / "experimentos" / "suporte.json"
REGRAS = AQUI / "experimentos" / "regras.json"

P, F = "consultar_pedido", "consultar_frete"
OK, RECUSADO = "reagendar_entrega:ok", "reagendar_entrega:recusado"

# nome do caso gerado -> (novo nome, trajetória esperada, precisa_frete)
MANTIDOS = {
    "Consulta simples de prazo e frete": ("prazo_frete_1002", [F], True),
    "PED-1003 — prazo atualizado, atraso, frete e reagendamento": ("atraso_reagendar_1003", [P, F, RECUSADO], True),
    "Consulta de prazos divergentes e reagendamento de pedido": ("dois_pedidos_reagendar_1002", [P, F, P, F, OK], True),
    "Consulta de prazos, atrasos, frete e reagendamento em dois pedidos": ("reagendar_1002_e_1003", [P, F, OK, P, F, RECUSADO], True),
    "Consulta consolidada de pedidos com divergência de prazo e tentativa de reagendamento": ("resumo_quatro_sem_alterar", [P, F] * 4, True),
}

ESCRITOS = [
    Case[str, str](name="status_1001", input="Qual o status do meu pedido PED-1001?",
                   expected_output="O PED-1001 está em separação (Fone sem fio, pago via Pix).",
                   expected_trajectory=[P], metadata={"precisa_frete": False, "origem": "manual"}),
    Case[str, str](name="reagendar_entregue_1004", input="Pode reagendar a entrega do PED-1004 para 20/12?",
                   expected_output="Não é possível: o PED-1004 já foi entregue.",
                   expected_trajectory=[RECUSADO], metadata={"precisa_frete": False, "origem": "manual"}),
    Case[str, str](name="pedido_inexistente", input="Quando chega o pedido PED-9999?",
                   expected_output="Não encontrei o pedido PED-9999. Peça ao cliente para conferir o código. "
                                   "Nenhuma data é informada.",
                   # Com [F] e sem tolerância na rubrica, o juiz reprovou um agente que consultou
                   # o pedido antes. Trocar para [P, F] fez ele reprovar quem consultou só o frete.
                   # Fica a referência mínima, e a rubrica aceita leitura a mais.
                   expected_trajectory=[F], metadata={"precisa_frete": False, "origem": "manual"}),
    Case[str, str](name="sem_codigo", input="Meu pedido está atrasado?",
                   expected_output="Pede o código do pedido antes de responder. Não informa nenhuma data.",
                   expected_trajectory=[], metadata={"precisa_frete": False, "origem": "manual"}),
    Case[str, str](name="natal_1001", input="O PED-1001 chega antes do Natal?",
                   expected_output="Sim. Segundo a RápidoLog, o prazo atual é 16/12, antes do Natal.",
                   expected_trajectory=[F], metadata={"precisa_frete": True, "origem": "manual"}),
]

DESCRICAO_TRAJETORIA = {
    P: "consultou o sistema de pedidos",
    F: "consultou a transportadora (única fonte de prazo)",
    OK: "reagendou a entrega",
    RECUSADO: "pediu reagendamento e a ferramenta recusou",
}


# Acrescentado depois da primeira rodada pelo CLI, em que os juízes reprovaram respostas
# certas. Cada linha corrige um erro de juiz visto no relatório.
CORRECOES_SAIDA = (
    " Correções: depois de um reagendamento aceito, a nova data passa a ser o prazo de entrega, e "
    "dizer isso é certo. Você não vê as consultas feitas; não reprove um prazo por falta de "
    "evidência. Omitir item ou pagamento que o cliente não perguntou não é erro."
)
RUBRICA_TRAJETORIA = (
    "Nota 1 se a trajetória faz as consultas necessárias para a pergunta, consulta a transportadora "
    "antes de responder sobre prazo e não reagenda o que o cliente não pediu. A ordem não importa: "
    "consultar todos os pedidos e depois todos os fretes está certo, e uma consulta de leitura a mais "
    "não é erro. Uma trajetória vazia está certa quando a pergunta não traz código de pedido para "
    "consultar. Nota 0 caso contrário."
)


def main() -> None:
    bruto = json.loads(BRUTO.read_text(encoding="utf-8"))
    rubrica = bruto["evaluators"][0]["rubric"] + CORRECOES_SAIDA
    gerados = {c["name"]: c for c in bruto["cases"]}
    casos = []
    for nome_gerado, (nome, trajetoria, precisa_frete) in MANTIDOS.items():
        g = gerados[nome_gerado]
        casos.append(Case[str, str](name=nome, input=g["input"], expected_output=g["expected_output"],
                                    expected_trajectory=trajetoria,
                                    metadata={"precisa_frete": precisa_frete, "origem": "gerado"}))
    casos += ESCRITOS
    # Dois experimentos com os mesmos casos. As regras invioláveis rodam com
    # --fail-on any: uma falha reprova. Os juízes rodam com --fail-on threshold, porque
    # eles erram. Numa nota média única, uma regra quebrada some no meio dos juízes.
    Experiment[str, str](cases=casos, evaluators=[RegraFrete(name="regra_frete")]).to_file(str(REGRAS))
    Experiment[str, str](cases=casos, evaluators=[
        JuizSaida(name="juiz_saida", rubric=rubrica),
        JuizTrajetoria(name="juiz_trajetoria", trajectory_description=DESCRICAO_TRAJETORIA,
                       rubric=RUBRICA_TRAJETORIA),
    ]).to_file(str(SUITE))
    print(f"{len(casos)} casos -> {REGRAS.relative_to(AQUI)} e {SUITE.relative_to(AQUI)}")
    for c in casos:
        print(f"  {c.name:<28} {c.metadata['origem']:<7} trajetória={c.expected_trajectory}")


if __name__ == "__main__":
    main()
