"""Módulo 4: GoalLoop, a versão leve de "quem constrói não é quem julga".

O GoalLoop é um plugin: depois de cada resposta, ele confere se ela cumpre um objetivo. Se não
cumpre, devolve o motivo ao agente como uma nova mensagem e o agente tenta de novo, até passar,
até max_attempts ou até o timeout. O objetivo pode ser:
  - um texto, julgado por um agente juiz que o plugin monta com o modelo do próprio agente;
  - uma função sua, que devolve True ou {"passed": False, "feedback": "..."}.

Aqui o agente escreve a nota da página de status do incidente INC-4127.

Rode da pasta source/pt:
    python -m modulo_4.goal_loop
"""

import re

from strands import Agent
from strands.vended_plugins.goal import GoalLoop

from comum.modelos import criar_modelo
from modulo_4.incidente import alerta_ler

PEDIDO = "Escreva a nota da página de status sobre o incidente INC-4127, para os clientes da loja."

# Objetivo em linguagem natural: o juiz é outro agente, com instruções de juiz.
OBJETIVO = (
    "No máximo 3 frases, sem jargão técnico (nada de pool, deploy, 503, SEV), dizendo o impacto para "
    "o cliente, o que está sendo feito e o horário da próxima atualização."
)


def validar(resposta, agente) -> bool | dict:
    """Objetivo como função: confere o que dá para conferir sem modelo.

    O feedback volta para o agente: ele precisa dizer o que está errado e o que fazer.
    """
    texto = " ".join(bloco["text"] for bloco in resposta["content"] if "text" in bloco)
    problemas = []
    frases = len(re.findall(r"[.!?](\s|$)", texto))
    if frases > 3:
        problemas.append(f"a nota tem {frases} frases; reescreva com no máximo 3, sem título")
    # Um horário perto de "atualização": só um horário qualquer deixaria passar o de início do incidente.
    if not re.search(r"atualiza\w*\W+(\w+\W+){0,6}?(às\s+)?\d{1,2}(h|:)\d{0,2}", texto, re.IGNORECASE):
        problemas.append("diga o horário da próxima atualização, como 15h30")
    proibidas = [p for p in ("pool", "deploy", "503", "sev", "rollback") if p in texto.lower()]
    if proibidas:
        problemas.append(f"tire os termos técnicos: {', '.join(proibidas)}")
    return True if not problemas else {"passed": False, "feedback": "; ".join(problemas)}


def rodar(rotulo: str, objetivo) -> None:
    laco = GoalLoop(goal=objetivo, max_attempts=3, timeout=120)
    agente = Agent(
        model=criar_modelo(),
        system_prompt="Você escreve comunicados para clientes de uma loja online.",
        tools=[alerta_ler],
        plugins=[laco],
        callback_handler=None,
    )
    resposta = agente(PEDIDO)
    resultado = laco.last_result(agente)
    print(f"\n=== {rotulo}: {'passou' if resultado.passed else 'não passou'} "
          f"em {len(resultado.attempts)} tentativa(s), parada: {resultado.stop_reason}")
    for tentativa in resultado.attempts:
        situacao = "passou" if tentativa.passed else f"reprovada: {tentativa.feedback}"
        print(f"  tentativa {tentativa.attempt}: {situacao}")
    print(f"\n{resposta}")


def main() -> None:
    rodar("objetivo em texto, com juiz", OBJETIVO)
    rodar("objetivo em função", validar)


if __name__ == "__main__":
    main()
