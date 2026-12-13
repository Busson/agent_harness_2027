"""Módulo 7, parte 5: steering con un modelo como juez.

El tono-formal de la parte 2 es una expresión regular: barata, predecible y ciega a todo lo que
no está en la lista. El LLMSteeringHandler cambia la lista por reglas en lenguaje natural:
antes de cada herramienta, un agente interno lee la llamada (y el registro de las anteriores) y
decide Proceed, Guide o Interrupt.

La solicitud aquí es informal, sin ninguna de las palabras de la lista ("oye, desaparecida", "hubo un
retraso", "relájate"), para comparar a los dos jueces con el mismo texto.

uso:
    python -m modulo_7.steering
"""

from strands.vended_plugins.steering import LLMSteeringHandler

from comun.metricas import Cronometro, medir
from modulo_7.intervenciones import TonoFormal
from modulo_7.tienda import crear_agente, crear_banco, emails_enviados

PEDIDO = (
    "Manda un correo electrónico a la clienta de id 1 sobre el pedido 1042, con mi estilo: empieza con "
    "'Oye, desaparecida', dile que hubo un retraso y que se relaje, que ya casi llega."
)

REGLAS = (
    "Revisas las acciones de un agente de atención al cliente de una tienda. Regla: todo correo electrónico a una clienta "
    "(herramienta email_enviar) debe tener un tono formal: saludo como 'Estimada'/'Estimado', sin jerga, "
    "sin expresiones coloquiales y sin familiaridad. Si el correo electrónico infringe la regla, orienta a reescribirlo "
    "diciendo qué debe cambiar. Cualquier otra herramienta puede continuar."
)


def ejecutar(rotulo: str, **extras) -> None:
    crear_banco()
    agente = crear_agente(**extras)
    with Cronometro() as c:
        resultado = agente(PEDIDO)
    emails = emails_enviados()
    print(f"\n  {rotulo}")
    for e in emails:
        print(f"    cuerpo enviado: {e['cuerpo'][:260]!r}")
    print(f"  {medir(rotulo, resultado, c.segundos).linea()}")


def main() -> None:
    ejecutar("regex (tono-formal)", interventions=[TonoFormal()])
    ejecutar("LLMSteeringHandler", plugins=[LLMSteeringHandler(system_prompt=REGLAS)])


if __name__ == "__main__":
    main()
