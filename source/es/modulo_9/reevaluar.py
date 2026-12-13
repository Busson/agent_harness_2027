"""Vuelve a aplicar un evaluador determinista a informes ya guardados, sin ejecutar el agente de nuevo.

Las respuestas y las trayectorias quedan en el informe de la ejecución de strands-evals. Para cambiar
una regla en el código y ver el efecto en las ejecuciones anteriores, basta con volver a leer el archivo.

    python reevaluar.py salida/v1/informe_B.json salida/informe_B.json
"""

import json
import sys

from strands_evals.types.evaluation import EvaluationData

from jueces import ReglaFlete

regla = ReglaFlete(name="regla_envio")
for camino in sys.argv[1:]:
    informe = json.load(open(camino, encoding="utf-8"))
    casos = [c for c in informe["cases"] if c["evaluator"] == "regla_envio"]
    fallas = []
    for c in casos:
        dado = EvaluationData[str, str](input=c["input"], actual_output=c["actual_output"],
                                        actual_trajectory=c["actual_trajectory"], metadata=c["metadata"],
                                        name=c["name"])
        salida = regla.evaluate(dado)[0]
        if not salida.test_pass:
            fallas.append(f"{c['name']}: {salida.reason} | {c['actual_trajectory']}")
    print(f"{camino}: {len(casos) - len(fallas)}/{len(casos)}")
    for f in fallas:
        print(f"  {f}")
