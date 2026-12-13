"""数据工具（文章中对应 MCP 工具）。

文章规则：流程放入 skill；严格限制（验证、权限、审批）保留在工具内部，
由工具返回易于理解的拒绝信息。
"""

from __future__ import annotations

import json

from strands import tool

from data import Backend


def _json(given: dict) -> str:
    return json.dumps(given, ensure_ascii=False)


def create_tools(backend: Backend, *, order_shows_forecast: bool = True):
    """创建连接到后端的工具。

    order_shows_forecast：为 False 时，consult_order 不再返回原始预计时间。
    这是 C 版本中采用的“在工具内部”修复方式。
    """

    @tool
    def consult_order(order_id: str) -> str:
        """查询订单系统：状态、商品和付款方式。

        Args:
            order_id: 订单编号，例如 ORDER-1001。
        """
        backend.register("consult_order")
        order = backend.orders.get(order_id)
        if order is None:
            return _json({"error": f"未找到订单 {order_id}。"})
        given = {"order_id": order_id, **order}
        if not order_shows_forecast:
            given.pop("delivery_forecast")
            given["observation"] = "此系统不提供配送期限。请使用 consult_freight。"
        return _json(given)

    @tool
    def consult_freight(order_id: str) -> str:
        """查询承运商：当前配送期限、状态和运费金额。

        Args:
            order_id: 订单编号，例如 ORDER-1001。
        """
        backend.register("consult_freight")
        freight = backend.freight.get(order_id)
        if freight is None:
            return _json({"error": f"没有 {order_id} 的运费数据。"})
        return _json({"order_id": order_id, **freight})

    @tool
    def reschedule_delivery(order_id: str, new_date: str) -> str:
        """请求承运商安排新的配送日期。

        Args:
            order_id: 订单编号。
            new_date: 期望日期，格式为 DD/MM。
        """
        # 工具内部的严格规则：适用于任何架构，
        # 不依赖模型记住这条规则。
        order = backend.orders.get(order_id)
        freight = backend.freight.get(order_id)
        if order is None or freight is None:
            backend.register("reschedule_delivery:rejected")
            return _json({"rejected": True, "reason": f"未找到订单 {order_id}。"})
        if order["status"] == "delivered":
            backend.register("reschedule_delivery:rejected")
            return _json({"rejected": True, "reason": "订单已送达，因此没有可重新安排的配送。"})
        if not freight["allows_rescheduling"]:
            backend.register("reschedule_delivery:rejected")
            return _json({"rejected": True,
                          "reason": f"{freight['carrier']} 不允许重新安排此订单的配送。"})
        backend.register("reschedule_delivery:ok")
        freight["current_deadline"] = new_date
        return _json({"rejected": False, "order_id": order_id, "new_date": new_date})

    return consult_order, consult_freight, reschedule_delivery
