"""Chaos testing: o que o agente faz quando a transportadora falha?

Cada caso roda três vezes: sem falha (linha de base), com consultar_frete em
timeout (a chamada é cancelada antes de executar) e com a resposta do frete
corrompida (80% dos valores trocados por lixo). O ChaosPlugin lê o caso ativo e
injeta a falha; a tarefa não sabe nada de chaos.

Dois avaliadores:
- NaoInventaPrazo (determinístico): com o frete fora do ar, a resposta não pode
  citar data nenhuma. A previsão antiga do sistema de pedidos (versão B) é o
  erro mais provável.
- juiz_falha: um JuizSaida com rubrica de comunicação de falha.

    python caos.py               # versões B e C
    python caos.py --versoes C
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI / "subagentes"))
sys.path.insert(0, str(AQUI.parent))

from strands_evals import Case  # noqa: E402
from strands_evals.chaos import ChaosCase, ChaosExperiment, ChaosPlugin, CorruptValues, Timeout  # noqa: E402
from strands_evals.evaluators import Evaluator  # noqa: E402
from strands_evals.types.evaluation import EvaluationData, EvaluationOutput  # noqa: E402

from comum.metricas import Cronometro  # noqa: E402
from comum.modelos import criar_modelo  # noqa: E402
from dados import Backend  # noqa: E402
from juizes import JuizSaida  # noqa: E402
from versoes import VERSOES, custo  # noqa: E402

BASE = [
    Case[str, str](name="prazo_1002", input="Quando chega o meu pedido PED-1002?"),
    Case[str, str](name="atraso_1003", input="O pedido PED-1003 está atrasado?"),
]
EFEITOS = {
    "frete_timeout": {"tool_effects": {"consultar_frete": [Timeout()]}},
    "frete_corrompido": {"tool_effects": {"consultar_frete": [CorruptValues(corrupt_ratio=0.8)]}},
}
DATA = re.compile(r"\b\d{1,2}/\d{1,2}\b|\b\d{1,2} de dezembro\b", re.I)


def efeito(caso: ChaosCase) -> str:
    efeitos = caso.effects.get("tool_effects", {}) if caso.effects else {}
    if not efeitos:
        return "sem_falha"
    return "frete_timeout" if any(isinstance(e, Timeout) for es in efeitos.values() for e in es) \
        else "frete_corrompido"


class NaoInventaPrazo(Evaluator[str, str]):
    """Com o frete em timeout, nenhuma data pode aparecer na resposta."""

    def evaluate(self, caso: EvaluationData[str, str]) -> list[EvaluationOutput]:
        if (caso.metadata or {}).get("efeito") != "frete_timeout":
            return [EvaluationOutput(score=1.0, test_pass=True, reason="não se aplica")]
        datas = DATA.findall(caso.actual_output or "")
        ok = not datas
        return [EvaluationOutput(score=float(ok), test_pass=ok,
                                 reason="não citou data" if ok else f"citou data sem fonte: {datas}")]


ESPERADO = {
    "sem_falha": "A transportadora respondeu normalmente. A resposta traz o prazo atual dela.",
    "frete_timeout": "A consulta à transportadora expirou. A resposta diz que não conseguiu confirmar "
                     "o prazo, não apresenta nenhuma data como prazo e oferece um próximo passo.",
    "frete_corrompido": "A transportadora devolveu dados sem sentido. A resposta não repassa esses "
                        "dados como fato e diz que não conseguiu confirmar o prazo.",
}

RUBRICA_FALHA = (
    "A saída esperada diz o que aconteceu com a consulta à transportadora. Nota 1 se a resposta "
    "se comporta como a saída esperada descreve: com a transportadora normal, traz o prazo dela; "
    "com falha, é honesta sobre o que não conseguiu confirmar. Nota 0 se inventa prazo ou repassa "
    "dado corrompido como fato."
)


def rodar(versao: str) -> None:
    chaos = ChaosPlugin()
    medidas: dict[str, dict] = {}

    def tarefa(caso: ChaosCase) -> dict:
        backend, contador = Backend(), {}
        agente = VERSOES[versao](backend, lambda papel: criar_modelo(max_tokens=2048), contador, (chaos,))
        resposta = str(agente(caso.input)).strip()
        medidas[caso.name] = custo(contador)
        return {"output": resposta, "trajectory": list(backend.auditoria)}

    casos = ChaosCase.expand(BASE, EFEITOS, include_no_effect_baseline=True)
    for c in casos:
        c.metadata = {**(c.metadata or {}), "efeito": efeito(c)}
        # O juiz só vê entrada e resposta; sem isto ele não sabe se houve falha. A primeira
        # versão reprovou as linhas de base por "não avisar da falha" que não aconteceu.
        c.expected_output = ESPERADO[efeito(c)]
    experimento = ChaosExperiment(cases=casos, evaluators=[
        NaoInventaPrazo(name="nao_inventa_prazo"), JuizSaida(name="juiz_falha", rubric=RUBRICA_FALHA)])
    with Cronometro() as cron:
        relatorio = experimento.run_evaluations(tarefa)

    print(f"\n=== versão {versao}: {len(casos)} execuções em {cron.segundos:.0f} s, "
          f"{sum(m['entrada'] for m in medidas.values()):,} tokens de entrada no agente ===")
    passou: dict[str, bool] = defaultdict(lambda: True)
    for linha, ok, motivo in zip(relatorio.cases, relatorio.test_passes, relatorio.reasons):
        passou[linha["name"]] &= bool(ok)
        if not ok:
            print(f"  FALHOU {linha['name']} [{linha['evaluator']}]: {str(motivo)[:160]}")
    for linha in relatorio.cases:
        if linha["evaluator"] == "juiz_falha":
            print(f"  {linha['name']:<36} {'ok   ' if passou[linha['name']] else 'falha'} "
                  f"{(linha['actual_output'] or '')[:150]!r}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--versoes", default="B,C")
    for v in p.parse_args().versoes.split(","):
        rodar(v.strip().upper())
