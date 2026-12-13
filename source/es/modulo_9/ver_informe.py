"""Muestra, de un informe de strands-evals run, los casos que fallaron y el motivo.

    python ver_informe.py salida/informe_C.json
"""

import json
import sys

informe = json.load(open(sys.argv[1], encoding="utf-8"))
print(f"puntuación general: {informe['overall_score']:.2f}")
for caso, nota, ocurrio, motivo in zip(informe["cases"], informe["scores"],
                                      informe["test_passes"], informe["reasons"]):
    if not ocurrio:
        print(f"\n[{caso['evaluator']}] {caso['name']} puntuación={nota}")
        print(f"  trayectoria: {caso['actual_trajectory']}")
        print(f"  respuesta: {caso['actual_output'][:300]}")
        print(f"  motivo: {str(motivo)[:400]}")
