"""订单系统和承运商的模拟（mock）数据。

每次运行都会创建一个新的 Backend，同时保存一份审计记录，
记录对系统发起的所有调用。eval 使用这份记录作为轨迹：它展示智能体实际查询了什么，
无论它是单个循环，还是带有子智能体的编排器。
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

ORDERS = {
    "ORDER-1001": {
        "client": "Marina",
        "status": "分拣中",
        "items": ["无线耳机"],
        "payment": "Pix",
        "delivery_forecast": "16/12",  # 订单系统中的原始预计日期
    },
    "ORDER-1002": {
        "client": "Marina",
        "status": "运输中",
        "items": ["办公椅"],
        "payment": "分 3x 付款",
        "delivery_forecast": "15/12",  # 已过时：承运商重新安排了日期
    },
    "ORDER-1003": {
        "client": "Rafael",
        "status": "运输中",
        "items": ["27 英寸显示器"],
        "payment": "Boleto",
        "delivery_forecast": "14/12",  # 已过时：发生了延误
    },
    "ORDER-1004": {
        "client": "Rafael",
        "status": "已送达",
        "items": ["键盘"],
        "payment": "Pix",
        "delivery_forecast": "10/12",
    },
}

# 关于配送的事实来源：承运商。
SHIPPING = {
    "ORDER-1001": {"carrier": "RápidoLog", "current_deadline": "16/12", "situation": "等待揽收",
                 "shipping_cost": "R$ 19,90", "allows_rescheduling": True},
    "ORDER-1002": {"carrier": "RápidoLog", "current_deadline": "18/12", "situation": "因订单量较大而重新安排",
                 "shipping_cost": "R$ 49,90", "allows_rescheduling": True},
    "ORDER-1003": {"carrier": "Via Norte", "current_deadline": "19/12", "situation": "配送中心延误",
                 "shipping_cost": "R$ 32,50", "allows_rescheduling": False},
    "ORDER-1004": {"carrier": "Via Norte", "current_deadline": "10/12", "situation": "已送达",
                 "shipping_cost": "R$ 15,00", "allows_rescheduling": False},
}


@dataclass
class Backend:
    """一次运行的模拟系统，同时记录审计信息。"""

    orders: dict = field(default_factory=lambda: copy.deepcopy(ORDERS))
    freight: dict = field(default_factory=lambda: copy.deepcopy(SHIPPING))
    audit: list[str] = field(default_factory=list)

    def register(self, event_record: str) -> None:
        self.audit.append(event_record)
