"""Módulo 1: o menor agente útil, conversando no terminal.

Um agente no Strands é um modelo, um prompt de sistema e ferramentas,
ligados por um laço: o modelo pede uma ferramenta, o SDK executa, o resultado
volta para o modelo, até ele responder sem pedir mais nada.

O agente guarda a conversa entre uma pergunta e outra (agente.messages),
então dá para fazer perguntas de continuação.

Rode da pasta source/pt:
    python -m modulo_1.agente_minimo

Perguntas para testar:
    Quantos dias faltam para 15 de janeiro de 2027?
    Em que dia da semana cai essa data, e quantas semanas inteiras faltam?
    Quanto é 15% de 4.200 vezes 12?
"""

import ast
import operator
from datetime import date

from strands import Agent, tool
from strands.vended_tools import http_request

from comum.modelos import criar_modelo, nome_do_modelo

DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]


@tool
def dias_ate(data_iso: str) -> int:
    """Conta quantos dias faltam de hoje até uma data. Negativo se a data já passou.

    Args:
        data_iso: Data no formato AAAA-MM-DD, por exemplo 2027-01-15.
    """
    return (date.fromisoformat(data_iso) - date.today()).days


@tool
def dia_da_semana(data_iso: str) -> str:
    """Diz em que dia da semana cai uma data.

    Args:
        data_iso: Data no formato AAAA-MM-DD, por exemplo 2027-01-15.
    """
    return DIAS[date.fromisoformat(data_iso).weekday()]


_OPERACOES = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.FloorDiv: operator.floordiv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _avaliar(no: ast.AST) -> float:
    if isinstance(no, ast.Constant) and isinstance(no.value, (int, float)):
        return no.value
    if isinstance(no, ast.BinOp) and type(no.op) in _OPERACOES:
        esquerda, direita = _avaliar(no.left), _avaliar(no.right)
        if isinstance(no.op, ast.Pow) and abs(direita) > 100:
            raise ValueError("expoente maior que 100 não é aceito")
        return _OPERACOES[type(no.op)](esquerda, direita)
    if isinstance(no, ast.UnaryOp) and type(no.op) in _OPERACOES:
        return _OPERACOES[type(no.op)](_avaliar(no.operand))
    raise ValueError("use só números, parênteses e + - * / // % **")


@tool
def calcular(expressao: str) -> float:
    """Calcula uma expressão aritmética. Use em vez de fazer contas de cabeça.

    Aceita números, parênteses e os operadores + - * / // % **.
    Não aceita variáveis nem funções. Use ponto como separador decimal.

    Args:
        expressao: A conta, por exemplo (4200 * 0.15) * 12.
    """
    return _avaliar(ast.parse(expressao, mode="eval").body)


agente = Agent(
    model=criar_modelo(),
    system_prompt=(
        "Você é um assistente direto. Responda em português, em no máximo três frases. "
        "Use as ferramentas para datas e contas em vez de calcular de cabeça."
    ),
    tools=[dias_ate, dia_da_semana, calcular, http_request],
)


def conversar() -> None:
    print(f"Modelo: {nome_do_modelo()}")
    print("Pergunte o que quiser. Digite 'sair' para terminar.\n")
    while True:
        try:
            pergunta = input("você> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if pergunta.lower() in {"sair", "exit", "quit"}:
            break
        if not pergunta:
            continue

        # A saída padrão do agente imprime a resposta em streaming e uma linha
        # "Tool #N: nome" a cada ferramenta que o modelo pede.
        resultado = agente(pergunta)
        usadas = list(resultado.metrics.tool_metrics)
        print(f"\n  [parada: {resultado.stop_reason} | ferramentas até agora: {', '.join(usadas) or 'nenhuma'}]\n")


if __name__ == "__main__":
    conversar()
