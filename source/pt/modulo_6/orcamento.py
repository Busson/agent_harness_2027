"""Módulo 6: limites de turnos e de tokens, cancelamento e uma resposta útil quando o orçamento acaba.

Os limites vão em cada chamada, em `limits`. Quando um deles é atingido, o laço para na virada
do turno seguinte, sem exceção, e o motivo fica em `resultado.stop_reason`: limit_turns,
limit_total_tokens ou limit_output_tokens. O cancelamento vem de fora, por um threading.Event
passado em `cancel_signal`, e termina com stop_reason "cancelled".

Parar não basta: a última mensagem costuma ser um pedido de ferramenta, sem texto para a pessoa.
A função fechar_com_o_que_tem() faz mais uma chamada, sem ferramentas, com a conversa até ali,
e pede a melhor resposta possível com o que já foi apurado e o que faltou verificar.

Rode da pasta source/pt:
    python -m modulo_6.orcamento
"""

import threading

from strands import Agent

from comum.metricas import Cronometro, Medida, medir
from modulo_6.assistente import PROMPT, TAREFA, acerto, criar_assistente

FECHAMENTO = (
    "O orçamento desta investigação acabou e não dá para usar mais ferramentas. Com o que já foi "
    "apurado acima, responda à pessoa de plantão: o que já se sabe (com as evidências), a melhor "
    "hipótese de causa e o que ainda falta verificar."
)


def fechar_com_o_que_tem(agente: Agent):
    """Mais uma chamada ao modelo, sem ferramentas, sobre a conversa que parou no limite."""
    mensagens = [dict(m) for m in agente.messages]
    # A conversa pode terminar num pedido de ferramenta sem resultado (o laço parou antes de
    # executá-la). O modelo exige um resultado para cada pedido, então esse pedido sai.
    if mensagens and mensagens[-1]["role"] == "assistant":
        sem_pedido = [b for b in mensagens[-1]["content"] if "toolUse" not in b]
        mensagens[-1] = {**mensagens[-1], "content": sem_pedido}
        if not sem_pedido:
            mensagens.pop()
    redator = Agent(
        model=agente.model,
        system_prompt=PROMPT,
        messages=mensagens,
        callback_handler=None,
    )
    return redator(FECHAMENTO)


def somar(*medidas: Medida, rotulo: str) -> Medida:
    return Medida(
        rotulo,
        sum(m.chamadas_ao_modelo for m in medidas),
        sum(m.tokens_entrada for m in medidas),
        sum(m.tokens_saida for m in medidas),
        sum(m.segundos for m in medidas),
    )


def rodar(rotulo: str, limits=None, cancelar_apos: float | None = None) -> None:
    agente = criar_assistente()
    sinal = threading.Event()
    if cancelar_apos is not None:
        threading.Timer(cancelar_apos, sinal.set).start()
    with Cronometro() as c:
        resultado = agente(TAREFA, limits=limits, cancel_signal=sinal)
    medida = medir(rotulo, resultado, c.segundos)
    texto = str(resultado).strip()
    linha = f"{medida.linha()} parada={resultado.stop_reason:<19}"

    if resultado.stop_reason != "end_turn":
        print(f"--- {rotulo}: parou por {resultado.stop_reason}; texto ao parar: {len(texto)} caracteres")
        with Cronometro() as c2:
            final = fechar_com_o_que_tem(agente)
        fechamento = medir("fechamento", final, c2.segundos)
        texto = str(final).strip()
        total = somar(medida, fechamento, rotulo=f"{rotulo} + fechamento")
        linha += f"\n{total.linha()} parada=end_turn"
    print(f"--- {rotulo}\n{texto}\n")
    RESUMO.append(f"{linha}  acerto {acerto(texto)}")


RESUMO: list[str] = []


def main() -> None:
    rodar("sem limite")
    rodar("limite de 3 turnos", limits={"turns": 3})
    rodar("limite de 8 mil tokens", limits={"total_tokens": 8000})
    rodar("limite de 5 mil tokens", limits={"total_tokens": 5000})
    rodar("cancelado após 4 s", cancelar_apos=4.0)
    print("\n".join(RESUMO))


if __name__ == "__main__":
    main()
