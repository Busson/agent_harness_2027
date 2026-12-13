"""Mostra, de um relatório do strands-evals run, os casos que falharam e o motivo.

    python ver_relatorio.py saida/relatorio_C.json
"""

import json
import sys

relatorio = json.load(open(sys.argv[1], encoding="utf-8"))
print(f"nota geral: {relatorio['overall_score']:.2f}")
for caso, nota, passou, motivo in zip(relatorio["cases"], relatorio["scores"],
                                      relatorio["test_passes"], relatorio["reasons"]):
    if not passou:
        print(f"\n[{caso['evaluator']}] {caso['name']} nota={nota}")
        print(f"  trajetória: {caso['actual_trajectory']}")
        print(f"  resposta: {caso['actual_output'][:300]}")
        print(f"  motivo: {str(motivo)[:400]}")
