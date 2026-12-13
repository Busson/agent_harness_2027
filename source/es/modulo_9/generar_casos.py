"""Genera una suite de casos con ExperimentGenerator de Strands Evals.

El generador recibe el contexto (datos y herramientas) y devuelve casos con entrada,
salida esperada y trayectoria esperada, además de una rúbrica para el juez. El resultado
va a experimentos/generado_bruto.json. NO entra directamente en CI: revisa cada caso y
guarda la versión revisada en experimentos/soporte.json.

    python generar_casos.py            # 10 casos
    python generar_casos.py --casos 4
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI / "subagentes"))

from pydantic import create_model  # noqa: E402
from strands_evals.evaluators import OutputEvaluator  # noqa: E402
from strands_evals.generators import ExperimentGenerator  # noqa: E402

from comun.metricas import Cronometro  # noqa: E402
from comun.modelos import crear_modelo  # noqa: E402
from datos import ENVIO, PEDIDOS  # noqa: E402

CONTEXTO = f"""Agente de soporte de una tienda en línea, en español.
Herramientas:
- consultar_pedido(pedido_id): estado, artículos, pago (sistema de pedidos).
- consultar_flete(pedido_id): plazo actual, situación y valor del flete (transportadora).
- reagendar_entrega(pedido_id, nueva_fecha): rechaza pedidos entregados y transportadoras que no lo permiten.
Regla: el plazo de entrega solo es válido si lo informa la transportadora (consultar_flete).
pedidos: {json.dumps(PEDIDOS, ensure_ascii=False)}
Flete: {json.dumps(ENVIO, ensure_ascii=False)}"""

TAREA = ("Responder preguntas de clientes sobre pedidos, plazos, retrasos, flete y reprogramación, "
          "usando únicamente los datos de las herramientas.")


async def principal(n: int) -> None:
    generador = ExperimentGenerator[str, str](
        str, str,
        include_expected_output=True,
        include_expected_trajectory=True,
        model=crear_modelo(),
    )
    # En la versión 1.13.2, el generador ignora trajectory_type y declara la trayectoria como
    # list[Any]. La salida estructurada estricta de OpenAI rechaza este schema ("schema
    # must have a 'type' key") y no se genera ningún caso. Solución alternativa: recrear el
    # modelo interno del caso con list[str].
    generador._Case = create_model("_Case", name=(str, ...), input=(str, ...),
                                 expected_output=(str, ...), expected_trajectory=(list[str], ...))
    with Cronometro() as c:
        experimento = await generador.from_context_async(
            CONTEXTO, TAREA, num_cases=n, evaluator=OutputEvaluator)
    salida = AQUI / "experimentos" / "generado_bruto.json"
    salida.parent.mkdir(exist_ok=True)
    experimento.to_file(str(salida))
    print(f"{len(experimento.cases)} casos en {c.segundos:.1f} s -> {salida.relative_to(AQUI)}")
    for caso in experimento.cases:
        print(f"\n[{caso.name}] {caso.input}\n  esperado: {caso.expected_output}\n"
              f"  trayectoria: {caso.expected_trajectory}")
    rubrica = getattr(experimento.evaluators[0], "rubric", None)
    print(f"\nRúbrica generada:\n{rubrica}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--casos", type=int, default=10)
    asyncio.run(principal(p.parse_args().casos))
