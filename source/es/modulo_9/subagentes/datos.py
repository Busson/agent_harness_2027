"""Datos simulados (mock) del sistema de pedidos y de la transportadora.

Cada ejecución crea un Backend nuevo, que también guarda un registro de auditoría
con todas las llamadas realizadas a los sistemas. El eval usa este registro como
trayectoria: muestra lo que el agente consultó realmente, ya sea un bucle
único o un orquestador con subagentes.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

PEDIDOS = {
    "PED-1001": {
        "cliente": "Marina",
        "status": "en preparación",
        "item_list": ["Auriculares inalámbricos"],
        "pago": "Pix",
        "prevision_entrega": "16/12",  # previsión original del sistema de pedidos
    },
    "PED-1002": {
        "cliente": "Marina",
        "status": "en tránsito",
        "item_list": ["Silla de oficina"],
        "pago": "Tarjeta en 3 cuotas",
        "prevision_entrega": "15/12",  # desactualizada: la transportadora reprogramó
    },
    "PED-1003": {
        "cliente": "Rafael",
        "status": "en tránsito",
        "item_list": ["Monitor de 27 pulgadas"],
        "pago": "Boleto",
        "prevision_entrega": "14/12",  # desactualizada: hubo un retraso
    },
    "PED-1004": {
        "cliente": "Rafael",
        "status": "entregado",
        "item_list": ["Teclado"],
        "pago": "Pix",
        "prevision_entrega": "10/12",
    },
}

# Fuente de verdad sobre la entrega: la transportadora.
ENVIO = {
    "PED-1001": {"transportadora": "RápidoLog", "plazo_actual": "16/12", "situacion": "esperando recolección",
                 "costo_envio": "R$ 19,90", "permite_reprogramar": True},
    "PED-1002": {"transportadora": "RápidoLog", "plazo_actual": "18/12", "situacion": "reprogramada por volumen de pedidos",
                 "costo_envio": "R$ 49,90", "permite_reprogramar": True},
    "PED-1003": {"transportadora": "Via Norte", "plazo_actual": "19/12", "situacion": "retrasada en el centro de distribución",
                 "costo_envio": "R$ 32,50", "permite_reprogramar": False},
    "PED-1004": {"transportadora": "Via Norte", "plazo_actual": "10/12", "situacion": "entregada",
                 "costo_envio": "R$ 15,00", "permite_reprogramar": False},
}


@dataclass
class Backend:
    """Sistemas simulados de una ejecución, con registro de auditoría."""

    pedidos: dict = field(default_factory=lambda: copy.deepcopy(PEDIDOS))
    flete: dict = field(default_factory=lambda: copy.deepcopy(ENVIO))
    auditoria: list[str] = field(default_factory=list)

    def registrar(self, evento: str) -> None:
        self.auditoria.append(evento)
