"""Dados simulados (mock) do sistema de pedidos e da transportadora.

Cada execução cria um Backend novo, que também guarda um registro de auditoria
com todas as chamadas feitas aos sistemas. O eval usa esse registro como
trajetória: ele mostra o que o agente consultou de fato, seja ele um loop
único ou um orquestrador com subagentes.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

PEDIDOS = {
    "PED-1001": {
        "cliente": "Marina",
        "status": "em separação",
        "itens": ["Fone sem fio"],
        "pagamento": "Pix",
        "previsao_entrega": "16/12",  # previsão original do sistema de pedidos
    },
    "PED-1002": {
        "cliente": "Marina",
        "status": "em trânsito",
        "itens": ["Cadeira de escritório"],
        "pagamento": "Cartão em 3x",
        "previsao_entrega": "15/12",  # desatualizada: a transportadora remarcou
    },
    "PED-1003": {
        "cliente": "Rafael",
        "status": "em trânsito",
        "itens": ["Monitor 27 polegadas"],
        "pagamento": "Boleto",
        "previsao_entrega": "14/12",  # desatualizada: houve atraso
    },
    "PED-1004": {
        "cliente": "Rafael",
        "status": "entregue",
        "itens": ["Teclado"],
        "pagamento": "Pix",
        "previsao_entrega": "10/12",
    },
}

# Fonte da verdade sobre entrega: a transportadora.
FRETE = {
    "PED-1001": {"transportadora": "RápidoLog", "prazo_atual": "16/12", "situacao": "aguardando coleta",
                 "valor_frete": "R$ 19,90", "permite_reagendar": True},
    "PED-1002": {"transportadora": "RápidoLog", "prazo_atual": "18/12", "situacao": "remarcada por volume de pedidos",
                 "valor_frete": "R$ 49,90", "permite_reagendar": True},
    "PED-1003": {"transportadora": "Via Norte", "prazo_atual": "19/12", "situacao": "atrasada no centro de distribuição",
                 "valor_frete": "R$ 32,50", "permite_reagendar": False},
    "PED-1004": {"transportadora": "Via Norte", "prazo_atual": "10/12", "situacao": "entregue",
                 "valor_frete": "R$ 15,00", "permite_reagendar": False},
}


@dataclass
class Backend:
    """Sistemas simulados de uma execução, com registro de auditoria."""

    pedidos: dict = field(default_factory=lambda: copy.deepcopy(PEDIDOS))
    frete: dict = field(default_factory=lambda: copy.deepcopy(FRETE))
    auditoria: list[str] = field(default_factory=list)

    def registrar(self, evento: str) -> None:
        self.auditoria.append(evento)