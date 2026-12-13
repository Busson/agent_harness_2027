"""Módulo 6: guardar la conversación un día y retomarla al siguiente, por id de sesión.

El FileSessionManager guarda cada mensaje y el estado del agente en archivos JSON en cuanto
cambian. Un proceso nuevo que crea el agente con el mismo session_id comienza con la conversación
y el estado desde donde se detuvo el proceso anterior.

Ejecútalo desde la carpeta source/es, cada día en un proceso separado:
    python -m modulo_6.sesiones --dia 1
    python -m modulo_6.sesiones --dia 2
    python -m modulo_6.sesiones --dia 2 --sin-sesion     # el mismo pedido, sin la sesión de ayer
    python -m modulo_6.sesiones --eliminar                 # comienza desde cero
"""

import argparse
import shutil

from strands.session import FileSessionManager

from comun.metricas import Cronometro, medir
from modulo_6.asistente import SALIDA, acierto, crear_asistente

SESIONES = SALIDA / "sesiones"
SESION = "guardia-inc-4127"

DIA_1 = (
    "Comenzó un incidente, el INC-4127. Por ahora solo lee la alerta y el runbook y dime la severidad "
    "probable. Acordé dos cosas con la gerencia: quien responde por el incidente es Carla Menezes, y el "
    "resumen final irá al canal #crisis-checkout. Mi guardia terminó: mañana continuamos."
)
DIA_2 = (
    "¡Buenos días! Continuemos desde donde nos quedamos ayer: encuentra la causa raíz y escribe el resumen final para el "
    "canal que acordamos, indicando quién responde por el incidente."
)


def verificar_dia_2(texto: str) -> str:
    """El acierto técnico del módulo 4 más los dos acuerdos que solo existen en la conversación de ayer."""
    combinados = {"Carla": "Carla" in texto, "#crisis-checkout": "#crisis-checkout" in texto}
    recordados = [nombre for nombre, ok in combinados.items() if ok]
    return f"{acierto(texto)}; acuerdos {len(recordados)}/2 ({', '.join(recordados) or 'ninguno'})"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dia", type=int, choices=(1, 2), default=1)
    parser.add_argument("--sin-sesion", action="store_true", help="se ejecuta sin el FileSessionManager")
    parser.add_argument("--eliminar", action="store_true", help="elimina la sesión guardada y termina")
    args = parser.parse_args()

    if args.eliminar:
        shutil.rmtree(SESIONES, ignore_errors=True)
        print("Sesión eliminada.")
        return

    extras = {}
    if not args.sin_sesion:
        extras["session_manager"] = FileSessionManager(session_id=SESION, storage_dir=str(SESIONES))
    agente = crear_asistente(**extras)

    print(f"Mensajes al abrir: {len(agente.messages)}  |  estado: {agente.state.get()}")
    if args.dia == 1:
        agente.state.set("incidente", "INC-4127")
        agente.state.set("etapa", "triaje")

    with Cronometro() as c:
        resultado = agente(DIA_1 if args.dia == 1 else DIA_2)
    if args.dia == 2:
        agente.state.set("etapa", "causa encontrada")

    print(f"\n{resultado}\n")
    print(medir(f"día {args.dia}{' sin sesión' if args.sin_sesion else ''}", resultado, c.segundos).linea())
    print(f"Mensajes al cerrar: {len(agente.messages)}  |  estado: {agente.state.get()}")
    if args.dia == 2:
        print(f"Acierto: {verificar_dia_2(str(resultado))}")
    if not args.sin_sesion:
        archivos = sorted(p.relative_to(SESIONES).as_posix() for p in SESIONES.rglob("*.json"))
        print(f"\n{len(archivos)} archivos en salida/sesiones/, por ejemplo:")
        for nombre in archivos[:4]:
            print(f"  {nombre}")


if __name__ == "__main__":
    main()
