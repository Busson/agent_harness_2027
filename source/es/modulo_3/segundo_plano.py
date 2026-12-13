"""Módulo 3: una tarea larga en segundo plano, con Background Tasks.

El informe de entregas tarda 20 segundos. En primer plano, el bucle del agente se detiene y espera.
En segundo plano, la llamada devuelve de inmediato un aviso de tarea iniciada, el modelo continúa con
las otras preguntas y el resultado llega solo cuando está listo: Strands lo entrega como si el
modelo hubiera llamado a manage_background_task para obtenerlo.

Los segundos entre corchetes muestran cuándo ocurrió cada paso.

Ejecuta desde la carpeta source/es:
    python -m modulo_3.segundo_plano
"""

from strands import Agent

from comun.metricas import Cronometro, medir, tabla
from comun.modelos import crear_modelo
from comun.pasos import MostrarPasos
from modulo_3.base_interna import buscar_pedidos, generar_informe_entregas

PREGUNTA = (
    "Genera el informe de entregas de noviembre de 2026. "
    "Mientras tanto, dime cuántos pedidos están en tránsito y su valor total."
)

# always: estas herramientas siempre se ejecutan en segundo plan.
# agentic: el modelo elige, mediante un parámetro adicional que Strands agrega a la herramienta.
# never: nunca. Aquí solo el informe pasa a segundo plano y el modelo no elige nada.
SEGUNDO_PLANO = {"always": [generar_informe_entregas], "agentic": []}


def ejecutar(rotulo: str, background_tasks) -> object:
    agente = Agent(
        model=crear_modelo(),
        tools=[buscar_pedidos, generar_informe_entregas],
        background_tasks=background_tasks,
        callback_handler=MostrarPasos(mostrar_tiempo=True),
    )
    print(f"\n=== {rotulo}")
    with Cronometro() as tiempo:
        resultado = agente(PREGUNTA)
    print()
    return medir(rotulo, resultado, tiempo.segundos)


def main() -> None:
    medidas = [ejecutar("primer plano", None), ejecutar("segundo plano", SEGUNDO_PLANO)]
    print()
    print(tabla(medidas))


if __name__ == "__main__":
    main()
