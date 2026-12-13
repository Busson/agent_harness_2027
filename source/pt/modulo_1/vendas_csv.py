"""Módulo 1, laboratório: perguntas sobre um CSV de vendas.

O agente tem uma ferramenta própria que consulta o CSV, devolve a resposta
num schema fixo (saída estruturada) e roda com dois provedores diferentes,
sem mudar nada além do modelo.

Rode da pasta source/pt:
    python -m modulo_1.vendas_csv
    python -m modulo_1.vendas_csv "Qual região vendeu mais notebooks em março?"

O segundo provedor vem de STRANDS_MODEL_ALT (por exemplo openai/gpt-5.6-luna).
Sem ele, o script roda só com STRANDS_MODEL.
"""

import csv
import os
import sys
from collections import defaultdict
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field
from strands import Agent, tool

from comum.metricas import Cronometro, medir, tabela
from comum.modelos import criar_modelo, nome_do_modelo

CSV = Path(__file__).parent / "dados" / "vendas.csv"


def _linhas() -> list[dict]:
    with CSV.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


@tool
def vendas_resumir(
    agrupar_por: Literal["regiao", "produto", "mes"],
    mes: int | None = None,
    produto: str | None = None,
) -> dict:
    """Soma o faturamento (quantidade x preço) das vendas de 2026, agrupado por um campo.

    Use para qualquer pergunta sobre faturamento, ranking ou comparação entre
    regiões, produtos ou meses. Devolve o total por grupo, do maior para o menor.

    Args:
        agrupar_por: Campo de agrupamento.
        mes: Filtra um mês de 2026, de 1 a 6. Omita para o semestre inteiro.
        produto: Filtra um produto: Notebook, Monitor, Teclado, Mouse ou Headset.
    """
    totais: dict[str, float] = defaultdict(float)
    for linha in _linhas():
        linha_mes = int(linha["data"][5:7])
        if mes and linha_mes != mes:
            continue
        if produto and linha["produto"].lower() != produto.lower():
            continue
        chave = str(linha_mes) if agrupar_por == "mes" else linha[agrupar_por]
        totais[chave] += int(linha["quantidade"]) * float(linha["preco_unitario"])
    ordenado = sorted(totais.items(), key=lambda kv: kv[1], reverse=True)
    return {"total_por_grupo": [{"grupo": g, "faturamento": round(v, 2)} for g, v in ordenado]}


class RespostaVendas(BaseModel):
    """Resposta fixa que o agente devolve, seja qual for o modelo."""

    resposta: str = Field(description="Resposta em uma frase, em português.")
    valor_principal: float | None = Field(description="O número que responde à pergunta, em reais.")
    grupos_citados: list[str] = Field(description="Regiões, produtos ou meses citados na resposta.")


def perguntar(spec: str, pergunta: str):
    agente = Agent(
        model=criar_modelo(spec),
        system_prompt="Você analisa vendas. Use a ferramenta antes de responder; nunca invente números.",
        tools=[vendas_resumir],
        callback_handler=None,  # sem streaming no terminal: só o resultado final
    )
    with Cronometro() as c:
        resultado = agente(pergunta, structured_output_model=RespostaVendas)
    return resultado, c.segundos


if __name__ == "__main__":
    pergunta = sys.argv[1] if len(sys.argv) > 1 else "Qual região mais faturou no semestre, e quanto?"
    modelos = [nome_do_modelo()]
    if os.environ.get("STRANDS_MODEL_ALT"):
        modelos.append(os.environ["STRANDS_MODEL_ALT"])

    medidas = []
    for spec in modelos:
        resultado, segundos = perguntar(spec, pergunta)
        saida: RespostaVendas = resultado.structured_output
        print(f"\n[{spec}]\n{saida.model_dump_json(indent=2)}")
        medidas.append(medir(spec, resultado, segundos))

    print("\n" + tabela(medidas))
