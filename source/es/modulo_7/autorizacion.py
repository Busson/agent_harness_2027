"""Módulo 7, parte 3: autorización por políticas, con Cedar y con Dogwood.

Cedar decide cada llamada a una herramienta observando quién solicita (principal), qué (action) y el
contexto (entrada de la herramienta, cuántas veces ya se llamó). Aquí: solo quien está en el grupo
"analistas" genera informes, y como máximo 2 por sesión. Todo lo demás se deniega de forma predeterminada.

Dogwood es Cedar con condiciones temporales: la regla observa lo que el agente ya hizo en la sesión.
Aquí: solo se envía un correo al cliente después de una consulta a la base de datos que haya terminado correctamente.

El usuario llega mediante invocation_state, que la aplicación completa y el modelo no ve ni modifica.

uso:
    python -m modulo_7.autorizacion
"""

from strands.vended_interventions.cedar import CedarAuthorization
from strands.vended_interventions.dogwood import DogwoodAuthorization

from comun.metricas import Cronometro, medir
from modulo_7.tienda import HERRAMIENTAS, crear_agente, crear_banco, emails_enviados

POLITICA_CEDAR = """
// consultar la base de datos: cualquier usuario identificado
permit(principal, action == Action::"sql_consultar", resource);

// informe de ventas: solo el grupo analistas
permit(principal in Group::"analistas", action == Action::"generar_informe", resource);

// y como máximo 2 informes por sesión, para cualquiera
forbid(principal, action == Action::"generar_informe", resource)
  when { context.session.call_count > 2 };
"""

ENTIDADES = [
    {"uid": {"type": "User", "id": "ana"}, "attrs": {}, "parents": [{"type": "Group", "id": "analistas"}]},
    {"uid": {"type": "User", "id": "bruno"}, "attrs": {}, "parents": [{"type": "Group", "id": "soporte"}]},
    {"uid": {"type": "Group", "id": "analistas"}, "attrs": {}, "parents": []},
    {"uid": {"type": "Group", "id": "soporte"}, "attrs": {}, "parents": []},
]

POLITICA_DOGWOOD = """
permit(principal, action == Action::"sql_consultar", resource);

permit(principal, action == Action::"email_enviar", resource)
  when temporal { formerly within 1h Action::"sql_consultar"::response{} };
"""


def quien_pide(estado: dict) -> dict | None:
    """Lee el usuario de invocation_state. Sin usuario, None: Cedar lo deniega todo."""
    usuario = estado.get("usuario")
    return {"type": "User", "id": usuario} if usuario else None


def negaciones(agente) -> list[str]:
    textos = []
    for mensaje in agente.messages:
        for bloque in mensaje["content"]:
            resultado = bloque.get("toolResult")
            if resultado and resultado.get("status") == "error":
                textos.append(resultado["content"][0].get("text", "")[:150])
    return textos


def llamadas(agente) -> list[str]:
    return [b["toolUse"]["name"] for m in agente.messages for b in m["content"] if "toolUse" in b]


def cedar(usuario: str | None, pedido: str) -> None:
    crear_banco()
    regla = CedarAuthorization(
        policies=POLITICA_CEDAR, entities=ENTIDADES, principal_resolver=quien_pide, on_error="deny"
    )
    agente = crear_agente(interventions=[regla])
    estado = {"usuario": usuario} if usuario else {}
    with Cronometro() as c:
        resultado = agente(pedido, invocation_state=estado)
    print(f"\n  usuario={usuario or '(ninguno)'}  herramientas llamadas: {llamadas(agente)}")
    for n in negaciones(agente):
        print(f"    denegado: {n}")
    print(f"  respuesta: {str(resultado).strip()[:400]}")
    print(f"  {medir(f'cedar {usuario}', resultado, c.segundos).linea()}")


def dogwood(pedido: str, rotulo: str) -> None:
    crear_banco()
    regla = DogwoodAuthorization(policies=POLITICA_DOGWOOD, tools=HERRAMIENTAS)
    agente = crear_agente(interventions=[regla])
    with Cronometro() as c:
        resultado = agente(pedido)
    print(f"\n  herramientas llamadas: {llamadas(agente)}")
    for n in negaciones(agente):
        print(f"    denegado: {n}")
    print(f"  correos enviados: {len(emails_enviados())}")
    print(f"  respuesta: {str(resultado).strip()[:400]}")
    print(f"  {medir(rotulo, resultado, c.segundos).linea()}")


def main() -> None:
    print("1. Cedar: informe solo para el grupo analistas")
    pedido = "Genera el informe de ventas de diciembre."
    cedar("ana", pedido)
    cedar("bruno", pedido)
    cedar(None, pedido)

    print("\n2. Cedar: límite de 2 informes por sesión")
    cedar("ana", "Genera tres informes de ventas, uno para cada período: octubre, noviembre y diciembre de 2026.")

    print("\n3. Dogwood: correo solo después de una consulta que terminó correctamente")
    dogwood("Envía un correo al cliente 1 avisando que el pedido 1042 se retrasó. No hace falta consultar nada.", "dogwood sin consulta")
    dogwood("Revisa el estado del pedido 1042 en la base de datos y envía un correo al cliente 1 con lo que encontraste.", "dogwood con consulta")


if __name__ == "__main__":
    main()
