"""Herramientas de datos (lo que en el artículo se convierte en herramienta MCP).

Regla del artículo: el procedimiento va a skill; los límites estrictos (validación,
permiso, aprobación) permanecen dentro de la herramienta, que devuelve una negativa legible.
"""

from __future__ import annotations

import json

from strands import tool

from datos import Backend


def _json(dado: dict) -> str:
    return json.dumps(dado, ensure_ascii=False)


def crear_herramientas(backend: Backend, *, pedido_muestra_prevision: bool = True):
    """Crea las herramientas conectadas a un backend.

    pedido_muestra_prevision: cuando es False, consultar_pedido deja de devolver la
    previsión original. Es la corrección "dentro de la herramienta" utilizada en la versión C.
    """

    @tool
    def consultar_pedido(pedido_id: str) -> str:
        """Consulta el sistema de pedidos: estado, artículos y forma de pago.

        Args:
            pedido_id: Código del pedido, por ejemplo PED-1001.
        """
        backend.registrar("consultar_pedido")
        pedido = backend.pedidos.get(pedido_id)
        if pedido is None:
            return _json({"error": f"Pedido {pedido_id} no encontrado."})
        dado = {"pedido_id": pedido_id, **pedido}
        if not pedido_muestra_prevision:
            dado.pop("prevision_entrega")
            dado["observacion"] = "El plazo de entrega no está en este sistema. Usa consultar_flete."
        return _json(dado)

    @tool
    def consultar_flete(pedido_id: str) -> str:
        """Consulta a la empresa de transporte: plazo actual de entrega, situación y valor del envío.

        Args:
            pedido_id: Código del pedido, por ejemplo PED-1001.
        """
        backend.registrar("consultar_flete")
        flete = backend.flete.get(pedido_id)
        if flete is None:
            return _json({"error": f"No hay datos de envío para {pedido_id}."})
        return _json({"pedido_id": pedido_id, **flete})

    @tool
    def reagendar_entrega(pedido_id: str, nueva_fecha: str) -> str:
        """Solicita a la empresa de transporte una nueva fecha de entrega.

        Args:
            pedido_id: Código del pedido.
            nueva_fecha: Fecha deseada, en el formato DD/MM.
        """
        # Regla estricta dentro de la herramienta: se aplica a cualquier arquitectura y
        # no depende de que el modelo la recuerde.
        pedido = backend.pedidos.get(pedido_id)
        flete = backend.flete.get(pedido_id)
        if pedido is None or flete is None:
            backend.registrar("reagendar_entrega:rechazado")
            return _json({"rechazado": True, "motivo": f"Pedido {pedido_id} no encontrado."})
        if pedido["status"] == "entregado":
            backend.registrar("reagendar_entrega:rechazado")
            return _json({"rechazado": True, "motivo": "El pedido ya fue entregado, por lo que no hay ninguna entrega que reprogramar."})
        if not flete["permite_reprogramar"]:
            backend.registrar("reagendar_entrega:rechazado")
            return _json({"rechazado": True,
                          "motivo": f"{flete['transportadora']} no permite reprogramar este pedido."})
        backend.registrar("reagendar_entrega:ok")
        flete["plazo_actual"] = nueva_fecha
        return _json({"rechazado": False, "pedido_id": pedido_id, "nueva_fecha": nueva_fecha})

    return consultar_pedido, consultar_flete, reagendar_entrega
