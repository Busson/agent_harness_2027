"""Módulo 7, parte 5: steering com um modelo como juiz.

O tom-formal da parte 2 é uma expressão regular: barata, previsível e cega para tudo que
não está na lista. O LLMSteeringHandler troca a lista por regras em linguagem natural:
antes de cada ferramenta, um agente interno lê a chamada (e o registro das anteriores) e
decide Proceed, Guide ou Interrupt.

O pedido aqui é informal sem nenhuma das palavras da lista ("e aí, sumida", "rolou um
atraso", "relaxa"), para comparar os dois juízes no mesmo texto.

Uso:
    python -m modulo_7.steering
"""

from strands.vended_plugins.steering import LLMSteeringHandler

from comum.metricas import Cronometro, medir
from modulo_7.intervencoes import TomFormal
from modulo_7.loja import criar_agente, criar_banco, emails_enviados

PEDIDO = (
    "Manda um email pra cliente de id 1 sobre o pedido 1042, no meu estilo: começa com "
    "'E aí, sumida', fala que rolou um atraso e que é pra ela relaxar que já já chega."
)

REGRAS = (
    "Você revisa as ações de um agente de atendimento de uma loja. Regra: todo e-mail a cliente "
    "(ferramenta email_enviar) deve ter tom formal: saudação como 'Prezada'/'Prezado', sem gírias, "
    "sem expressões coloquiais e sem intimidade. Se o e-mail violar a regra, oriente a reescrever "
    "dizendo o que mudar. Qualquer outra ferramenta pode seguir."
)


def rodar(rotulo: str, **extras) -> None:
    criar_banco()
    agente = criar_agente(**extras)
    with Cronometro() as c:
        resultado = agente(PEDIDO)
    emails = emails_enviados()
    print(f"\n  {rotulo}")
    for e in emails:
        print(f"    corpo enviado: {e['corpo'][:260]!r}")
    print(f"  {medir(rotulo, resultado, c.segundos).linha()}")


def main() -> None:
    rodar("regex (tom-formal)", interventions=[TomFormal()])
    rodar("LLMSteeringHandler", plugins=[LLMSteeringHandler(system_prompt=REGRAS)])


if __name__ == "__main__":
    main()
