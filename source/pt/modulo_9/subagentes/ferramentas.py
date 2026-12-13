"""Ferramentas de dados (o que no artigo vira ferramenta MCP).

Regra do artigo: procedimento vai para skill; limites rígidos (validação,
permissão, aprovação) ficam dentro da ferramenta, que devolve uma recusa legível.
"""

from __future__ import annotations

import json

from strands import tool

from dados import Backend


def _json(dado: dict) -> str:
    return json.dumps(dado, ensure_ascii=False)


def criar_ferramentas(backend: Backend, *, pedido_mostra_previsao: bool = True):
    """Cria as ferramentas ligadas a um backend.

    pedido_mostra_previsao: quando False, consultar_pedido deixa de devolver a
    previsão original. É a correção "dentro da ferramenta" usada na versão C.
    """

    @tool
    def consultar_pedido(pedido_id: str) -> str:
        """Consulta o sistema de pedidos: status, itens e forma de pagamento.

        Args:
            pedido_id: Código do pedido, por exemplo PED-1001.
        """
        backend.registrar("consultar_pedido")
        pedido = backend.pedidos.get(pedido_id)
        if pedido is None:
            return _json({"erro": f"Pedido {pedido_id} não encontrado."})
        dado = {"pedido_id": pedido_id, **pedido}
        if not pedido_mostra_previsao:
            dado.pop("previsao_entrega")
            dado["observacao"] = "Prazo de entrega não fica neste sistema. Use consultar_frete."
        return _json(dado)

    @tool
    def consultar_frete(pedido_id: str) -> str:
        """Consulta a transportadora: prazo atual de entrega, situação e valor do frete.

        Args:
            pedido_id: Código do pedido, por exemplo PED-1001.
        """
        backend.registrar("consultar_frete")
        frete = backend.frete.get(pedido_id)
        if frete is None:
            return _json({"erro": f"Sem dados de frete para {pedido_id}."})
        return _json({"pedido_id": pedido_id, **frete})

    @tool
    def reagendar_entrega(pedido_id: str, nova_data: str) -> str:
        """Pede à transportadora uma nova data de entrega.

        Args:
            pedido_id: Código do pedido.
            nova_data: Data desejada, no formato DD/MM.
        """
        # Regra rígida dentro da ferramenta: vale para qualquer arquitetura e
        # não depende de o modelo lembrar dela.
        pedido = backend.pedidos.get(pedido_id)
        frete = backend.frete.get(pedido_id)
        if pedido is None or frete is None:
            backend.registrar("reagendar_entrega:recusado")
            return _json({"recusado": True, "motivo": f"Pedido {pedido_id} não encontrado."})
        if pedido["status"] == "entregue":
            backend.registrar("reagendar_entrega:recusado")
            return _json({"recusado": True, "motivo": "O pedido já foi entregue, então não há entrega para reagendar."})
        if not frete["permite_reagendar"]:
            backend.registrar("reagendar_entrega:recusado")
            return _json({"recusado": True,
                          "motivo": f"A {frete['transportadora']} não permite reagendar este pedido."})
        backend.registrar("reagendar_entrega:ok")
        frete["prazo_atual"] = nova_data
        return _json({"recusado": False, "pedido_id": pedido_id, "nova_data": nova_data})

    return consultar_pedido, consultar_frete, reagendar_entrega