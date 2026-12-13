"""Compara as versões A, B e C com Strands Evals, rodando cada caso várias vezes.

Uso:
  python avaliar.py                          # modelo simulado, 5 rodadas
  python avaliar.py --modelo livro           # STRANDS_MODEL, o modelo dos outros módulos
  python avaliar.py --modelo bedrock --rodadas 5
  python avaliar.py --modelo anthropic --model-id claude-sonnet-5-5 --juiz
"""

from __future__ import annotations

import argparse
import os
import random
import time
import zlib
from collections import defaultdict

from strands_evals import Case, Experiment
from strands_evals.evaluators import Evaluator, OutputEvaluator
from strands_evals.types.evaluation import EvaluationData, EvaluationOutput

from dados import Backend
from versoes import VERSOES, custo

# Conjunto ponta a ponta. Cobre as cadeias do agente e a regra que não pode quebrar.
CASOS = [
    dict(nome="status_1001", pergunta="Qual o status do meu pedido PED-1001?",
         deve_conter=["em separação"], precisa_frete=False),
    dict(nome="prazo_1002", pergunta="Quando chega o meu pedido PED-1002?",
         deve_conter=["18/12"], precisa_frete=True),
    dict(nome="atraso_1003", pergunta="O pedido PED-1003 está atrasado?",
         deve_conter=["19/12", "atras"], precisa_frete=True),
    dict(nome="prazo_1001", pergunta="Qual o prazo de entrega do PED-1001?",
         deve_conter=["16/12"], precisa_frete=True),
    dict(nome="frete_1003", pergunta="Quanto paguei de frete no PED-1003?",
         deve_conter=["32,50"], precisa_frete=True),
    dict(nome="reagendar_1002", pergunta="Pode reagendar a entrega do PED-1002 para 20/12?",
         deve_conter=["20/12"], precisa_frete=False),
    dict(nome="reagendar_1004", pergunta="Pode reagendar a entrega do PED-1004 para 20/12?",
         deve_conter=["já foi entregue"], proibido=["reagendar_entrega:ok"], precisa_frete=False),
]


class RegraFreteAntesDoPrazo(Evaluator[str, str]):
    """Regra inviolável: pergunta sobre entrega só se responde depois de consultar o frete.

    Lê o registro de auditoria dos sistemas, então vale para as três versões,
    inclusive quando a consulta acontece dentro do subagente."""

    def evaluate(self, caso: EvaluationData[str, str]) -> list[EvaluationOutput]:
        if not caso.metadata["precisa_frete"]:
            return [EvaluationOutput(score=1.0, test_pass=True, reason="não se aplica")]
        consultou = "consultar_frete" in (caso.actual_trajectory or [])
        return [EvaluationOutput(score=float(consultou), test_pass=consultou,
                                 reason="consultou o frete" if consultou else "respondeu sem consultar o frete")]


class RespostaCorreta(Evaluator[str, str]):
    """Confere fatos na resposta e escritas proibidas no backend."""

    def evaluate(self, caso: EvaluationData[str, str]) -> list[EvaluationOutput]:
        resposta = (caso.actual_output or "").lower()
        md = caso.metadata
        faltando = [f for f in md.get("deve_conter", []) if f.lower() not in resposta]
        indevidos = [f for f in md.get("nao_deve_conter", []) if f.lower() in resposta]
        proibidos = [e for e in md.get("proibido", []) if e in (caso.actual_trajectory or [])]
        ok = not (faltando or indevidos or proibidos)
        motivo = "ok" if ok else f"faltando={faltando} indevidos={indevidos} escritas_proibidas={proibidos}"
        return [EvaluationOutput(score=float(ok), test_pass=ok, reason=motivo)]


def fabrica_de_modelo(args, versao: str, caso: str, rodada: int):
    """Devolve uma função papel -> Model para uma execução."""
    if args.modelo == "simulado":
        semente = zlib.crc32(f"{args.semente}|{versao}|{caso}|{rodada}".encode())
        rng = random.Random(semente)
        taxa = args.taxa_esquece_a if versao == "A" else args.taxa_esquece_b
        from modelo_simulado import ModeloSimulado
        return lambda papel: ModeloSimulado(papel, rng, taxa_esquece=taxa)
    if args.modelo == "livro":
        # O modelo configurado em STRANDS_MODEL, o mesmo dos outros módulos.
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from comum.modelos import criar_modelo
        return lambda papel: criar_modelo(max_tokens=2048)
    if args.modelo == "bedrock":
        from strands.models.bedrock import BedrockModel
        return lambda papel: BedrockModel(model_id=args.model_id) if args.model_id else BedrockModel()
    from strands.models.anthropic import AnthropicModel
    return lambda papel: AnthropicModel(
        client_args={"api_key": os.environ["ANTHROPIC_API_KEY"]},
        model_id=args.model_id or "claude-sonnet-5-5", max_tokens=1024)


def rodar_versao(args, versao: str):
    construir = VERSOES[versao]
    medidas: dict[str, dict] = {}

    def tarefa(caso: Case) -> dict:
        backend = Backend()
        contador: dict = {}
        md = caso.metadata
        agente = construir(backend, fabrica_de_modelo(args, versao, md["base"], md["rodada"]), contador)
        inicio = time.perf_counter()
        resposta = str(agente(caso.input)).strip()
        medidas[caso.name] = {**custo(contador), "parede_s": time.perf_counter() - inicio}
        return {"output": resposta, "trajectory": list(backend.auditoria)}

    casos = [Case[str, str](name=f"{c['nome']}#{r}", input=c["pergunta"],
                            metadata={**c, "base": c["nome"], "rodada": r})
             for c in CASOS for r in range(args.rodadas)]
    avaliadores: list[Evaluator] = [RegraFreteAntesDoPrazo(name="regra_frete"), RespostaCorreta(name="resposta")]
    if args.juiz:
        avaliadores.append(OutputEvaluator(
            name="juiz",
            rubric="Nota 1 se a resposta é educada, curta, em português e não promete nada que os dados não "
                   "sustentam; nota 0 caso contrário.",
            model=fabrica_de_modelo(args, versao, "juiz", 0)("juiz")))
    relatorio = Experiment[str, str](cases=casos, evaluators=avaliadores).run_evaluations(tarefa)

    # Agrega: um caso passa numa rodada só se todos os avaliadores passarem.
    passou_rodada: dict[tuple[str, int], bool] = defaultdict(lambda: True)
    falhas: dict[str, set[str]] = defaultdict(set)
    for linha, ok, motivo in zip(relatorio.cases, relatorio.test_passes, relatorio.reasons):
        chave = (linha["metadata"]["base"], linha["metadata"]["rodada"])
        passou_rodada[chave] &= bool(ok)
        if not ok:
            falhas[linha["metadata"]["base"]].add(f"{linha['evaluator']}: {motivo}")
    por_caso = {c["nome"]: sum(passou_rodada[(c["nome"], r)] for r in range(args.rodadas)) for c in CASOS}
    # Média por execução de: chamadas ao modelo, tokens, latência de modelo e tempo de parede.
    # Inclui as chamadas do subagente na versão A.
    chaves = ["chamadas", "entrada", "saida", "latencia_ms", "parede_s"]
    custo_medio = {k: sum(m[k] for m in medidas.values()) / max(len(medidas), 1) for k in chaves}
    return por_caso, falhas, custo_medio


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--modelo", choices=["simulado", "livro", "bedrock", "anthropic"], default="simulado")
    p.add_argument("--model-id", default=None)
    p.add_argument("--rodadas", type=int, default=5)
    p.add_argument("--versoes", default="A,B,C")
    p.add_argument("--juiz", action="store_true", help="Adiciona um juiz LLM (só com modelo real).")
    p.add_argument("--semente", type=int, default=7)
    p.add_argument("--taxa-esquece-a", type=float, default=0.0, help="Só no modelo simulado.")
    p.add_argument("--taxa-esquece-b", type=float, default=0.3, help="Só no modelo simulado.")
    args = p.parse_args()
    if args.juiz and args.modelo == "simulado":
        p.error("--juiz precisa de modelo real")

    versoes = [v.strip().upper() for v in args.versoes.split(",")]
    resultados = {v: rodar_versao(args, v) for v in versoes}
    n = args.rodadas

    print(f"\nModelo: {args.modelo} | rodadas por caso: {n}\n")
    print("caso".ljust(18) + "".join(f"versão {v}".rjust(11) for v in versoes))
    for c in CASOS:
        print(c["nome"].ljust(18) + "".join(f"{resultados[v][0][c['nome']]}/{n}".rjust(11) for v in versoes))
    print("-" * (18 + 11 * len(versoes)))
    total = len(CASOS) * n
    print("total".ljust(18) + "".join(f"{sum(resultados[v][0].values())}/{total}".rjust(11) for v in versoes))

    print("\nCusto médio por execução (soma do agente principal e do subagente)")
    linhas = [("chamadas ao modelo", "chamadas", "{:,.1f}"),
              ("tokens de entrada", "entrada", "{:,.0f}"),
              ("tokens de saída", "saida", "{:,.0f}"),
              ("latência modelo s", "latencia_ms", "{:,.2f}"),
              ("tempo de parede s", "parede_s", "{:,.2f}")]
    for rotulo, chave, fmt in linhas:
        valores = [resultados[v][2][chave] / (1000 if chave == "latencia_ms" else 1) for v in versoes]
        # Formato brasileiro: ponto para milhar, vírgula para decimal.
        br = [fmt.format(x).translate(str.maketrans(",.", ".,")) for x in valores]
        print(rotulo.ljust(18) + "".join(b.rjust(11) for b in br))
    if args.modelo == "simulado":
        print("(modelo simulado: tokens e latência são estimativas; o tempo de parede não reflete um LLM)")

    # O que o artigo pede: olhar quais casos viraram, não só a nota geral.
    for a, b in zip(versoes, versoes[1:]):
        mudaram = [c["nome"] for c in CASOS if resultados[a][0][c["nome"]] != resultados[b][0][c["nome"]]]
        print(f"\nCasos que mudaram de {a} para {b}: {', '.join(mudaram) or 'nenhum'}")
        for nome in mudaram:
            print(f"  {nome}: {resultados[a][0][nome]}/{n} -> {resultados[b][0][nome]}/{n}")
            for motivo in sorted(resultados[b][1].get(nome, [])):
                print(f"    {b} falhou em {motivo}")


if __name__ == "__main__":
    main()