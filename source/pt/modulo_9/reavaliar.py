"""Reaplica um avaliador determinístico a relatórios já salvos, sem rodar o agente de novo.

As respostas e as trajetórias ficam no relatório do strands-evals run. Para mudar
uma regra em código e ver o efeito nas execuções passadas, basta reler o arquivo.

    python reavaliar.py saida/v1/relatorio_B.json saida/relatorio_B.json
"""

import json
import sys

from strands_evals.types.evaluation import EvaluationData

from juizes import RegraFrete

regra = RegraFrete(name="regra_frete")
for caminho in sys.argv[1:]:
    relatorio = json.load(open(caminho, encoding="utf-8"))
    casos = [c for c in relatorio["cases"] if c["evaluator"] == "regra_frete"]
    falhas = []
    for c in casos:
        dado = EvaluationData[str, str](input=c["input"], actual_output=c["actual_output"],
                                        actual_trajectory=c["actual_trajectory"], metadata=c["metadata"],
                                        name=c["name"])
        saida = regra.evaluate(dado)[0]
        if not saida.test_pass:
            falhas.append(f"{c['name']}: {saida.reason} | {c['actual_trajectory']}")
    print(f"{caminho}: {len(casos) - len(falhas)}/{len(casos)}")
    for f in falhas:
        print(f"  {f}")
