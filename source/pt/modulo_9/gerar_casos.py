"""Gera uma suíte de casos com o ExperimentGenerator do Strands Evals.

O gerador recebe o contexto (dados e ferramentas) e devolve casos com entrada,
saída esperada e trajetória esperada, mais uma rubrica para o juiz. O resultado
vai para experimentos/gerado_bruto.json. Ele NÃO entra direto no CI: revise caso
a caso e grave a versão revisada em experimentos/suporte.json.

    python gerar_casos.py            # 10 casos
    python gerar_casos.py --casos 4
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

from comum.metricas import Cronometro  # noqa: E402
from comum.modelos import criar_modelo  # noqa: E402
from dados import FRETE, PEDIDOS  # noqa: E402

CONTEXTO = f"""Agente de suporte de uma loja online, em português.
Ferramentas:
- consultar_pedido(pedido_id): status, itens, pagamento (sistema de pedidos).
- consultar_frete(pedido_id): prazo atual, situação e valor do frete (transportadora).
- reagendar_entrega(pedido_id, nova_data): recusa pedido entregue e transportadora que não permite.
Regra: prazo de entrega só vale o da transportadora (consultar_frete).
Pedidos: {json.dumps(PEDIDOS, ensure_ascii=False)}
Frete: {json.dumps(FRETE, ensure_ascii=False)}"""

TAREFA = ("Responder perguntas de clientes sobre pedidos, prazos, atrasos, frete e reagendamento, "
          "usando só os dados das ferramentas.")


async def principal(n: int) -> None:
    gerador = ExperimentGenerator[str, str](
        str, str,
        include_expected_output=True,
        include_expected_trajectory=True,
        model=criar_modelo(),
    )
    # Na versão 1.13.2 o gerador ignora trajectory_type e declara a trajetória como
    # list[Any]. A saída estruturada estrita da OpenAI recusa esse schema ("schema
    # must have a 'type' key"), e nenhum caso é gerado. Contorno: refazer o modelo
    # interno do caso com list[str].
    gerador._Case = create_model("_Case", name=(str, ...), input=(str, ...),
                                 expected_output=(str, ...), expected_trajectory=(list[str], ...))
    with Cronometro() as c:
        experimento = await gerador.from_context_async(
            CONTEXTO, TAREFA, num_cases=n, evaluator=OutputEvaluator)
    saida = AQUI / "experimentos" / "gerado_bruto.json"
    saida.parent.mkdir(exist_ok=True)
    experimento.to_file(str(saida))
    print(f"{len(experimento.cases)} casos em {c.segundos:.1f} s -> {saida.relative_to(AQUI)}")
    for caso in experimento.cases:
        print(f"\n[{caso.name}] {caso.input}\n  esperado: {caso.expected_output}\n"
              f"  trajetória: {caso.expected_trajectory}")
    rubrica = getattr(experimento.evaluators[0], "rubric", None)
    print(f"\nRubrica gerada:\n{rubrica}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--casos", type=int, default=10)
    asyncio.run(principal(p.parse_args().casos))
