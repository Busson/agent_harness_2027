"""模块 3：基于商店内部数据库（客户和订单）的自有工具。

这些是“好”的工具，按照“为智能体编写工具”的标准编写：
  - 少而精准：search_orders 在一次调用中解析客户、筛选条件和总额；
  - 使用资源前缀命名（clients_、orders_、report_）；
  - 返回具有标识性的信息：返回客户姓名而不只是 id，并提供摘要或详细格式；
  - 节省 token：设置合理的默认上限，并在列表被截断时发出提示；
  - 错误信息会说明下一步该怎么做。

用于对比的“坏”版本位于 compare_tools.py 中。
"""

import asyncio
import csv
import json
import unicodedata
from datetime import date
from pathlib import Path
from typing import Literal

from strands import tool

FOLDER = Path(__file__).resolve().parent
BASE = json.loads((FOLDER / "data" / "internal_base.json").read_text(encoding="utf-8"))
CLIENTS = {c["id"]: c for c in BASE["clients"]}
ORDERS = BASE["orders"]
STATUS = Literal["pending_shipment", "in_transit", "delivered", "canceled"]


def _without_accents(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def _find_customers(label_or_id: str) -> list[dict]:
    if label_or_id.upper() in CLIENTS:
        return [CLIENTS[label_or_id.upper()]]
    target = _without_accents(label_or_id)
    return [c for c in CLIENTS.values() if target in _without_accents(c["name"])]


def _parse_date(text: str, field: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValueError(f"{field}={text!r} 不是日期。请使用 AAAA-MM-DD 格式，例如 2026-11-01。")


@tool
def search_clients(name: str) -> list[dict]:
    """按客户姓名或姓名的一部分搜索商店客户。不区分大小写和重音符号。

    只有在需要联系信息或消除歧义时，才应在 search_orders 之前使用此工具；
    search_orders 已经可以直接接受客户姓名。

    Args:
        name: 客户姓名或姓名的一部分，例如 "marina" 或 "Souza"。也可以接受 id，例如 "C001"。
    """
    findings = _find_customers(name)
    if not findings:
        raise ValueError(f"姓名中没有 {name!r} 的客户。请尝试只输入姓氏或名字。")
    return findings


@tool
def search_orders(
    client: str | None = None,
    status: STATUS | None = None,
    since: str | None = None,
    until: str | None = None,
    limit: int = 20,
    output_format: Literal["summarized", "detailed"] = "summarized",
) -> dict:
    """使用筛选条件搜索商店订单，并返回订单列表和总额。

    所有筛选条件都是可选的，并且会同时生效。返回结果会提供找到的全部订单的数量和总金额，
    即使列表因 limit 而被截断。运输中和已送达的订单包含 tracking_code，承运商会使用该编号查询订单。

    Args:
        client: 客户姓名、姓名的一部分或客户 id，例如 "Marina Souza" 或 "C001"。
        status: 订单在商店中的状态。
        since: 订单起始日期（含当天），格式为 AAAA-MM-DD。
        until: 订单结束日期（含当天），格式为 AAAA-MM-DD。
        limit: 要列出的订单数量，范围为 1 到 100。总额不受此参数影响。
        output_format: "summarized" 返回 id、日期、客户、状态、金额和追踪码；
            "detailed" 还会添加每个订单中的商品。
    """
    orders = ORDERS
    if client:
        findings = _find_customers(client)
        if not findings:
            raise ValueError(f"姓名中没有 {client!r} 的客户。请使用 search_clients 确认拼写。")
        if len(findings) > 1:
            labels = ", ".join(f"{c['name']} ({c['id']})" for c in findings)
            raise ValueError(f"{client!r} 对应多个客户：{labels}。请改用 id 重复查询。")
        orders = [p for p in orders if p["client_id"] == findings[0]["id"]]
    if status:
        orders = [p for p in orders if p["status"] == status]
    if since:
        starting_point = _parse_date(since, "since")
        orders = [p for p in orders if date.fromisoformat(p["calendar_date"]) >= starting_point]
    if until:
        end = _parse_date(until, "until")
        orders = [p for p in orders if date.fromisoformat(p["calendar_date"]) <= end]

    limit = max(1, min(limit, 100))
    item_collection = []
    for p in orders[:limit]:
        line = {
            "id": p["id"],
            "calendar_date": p["calendar_date"],
            "client": CLIENTS[p["client_id"]]["name"],
            "status": p["status"],
            "value": p["value"],
        }
        if "tracking_code" in p:
            line["tracking_code"] = p["tracking_code"]
        if output_format == "detailed":
            line["items"] = p["items"]
        item_collection.append(line)

    response_data = {
        "found_items": len(orders),
        "total_value": round(sum(p["value"] for p in orders), 2),
        "orders": item_collection,
    }
    if len(orders) > limit:
        response_data["warning"] = f"列表已截断，显示 {limit} / {len(orders)} 条。请细化筛选条件或提高 limit。"
    return response_data


@tool
async def generate_delivery_report(month: str) -> str:
    """根据数据库中的全部订单，生成某个月的 CSV 配送报告。

    大约需要 20 秒。返回文件路径和按状态汇总的摘要。

    Args:
        month: 格式为 AAAA-MM 的月份，例如 "2026-11"。
    """
    try:
        year, number = (int(part) for part in month.split("-"))
        date(year, number, 1)
    except ValueError:
        raise ValueError(f"month={month!r} 不是月份。请使用 AAAA-MM 格式，例如 2026-11。")
    await asyncio.sleep(20)  # 模拟对商店系统的慢速查询
    of_month = [p for p in ORDERS if p["calendar_date"].startswith(f"{year}-{number:02d}")]
    output_data = FOLDER / "output_data"
    output_data.mkdir(exist_ok=True)
    file = output_data / f"deliveries-{year}-{number:02d}.csv"
    with file.open("w", newline="", encoding="utf-8") as f:
        file_writer = csv.writer(f)
        file_writer.writerow(["订单", "日期", "客户", "州", "状态", "金额"])
        for p in of_month:
            c = CLIENTS[p["client_id"]]
            file_writer.writerow([p["id"], p["calendar_date"], c["name"], c["uf"], p["status"], p["value"]])
    count: dict[str, int] = {}
    for p in of_month:
        count[p["status"]] = count.get(p["status"], 0) + 1
    summary = ", ".join(f"{n} {s}" for s, n in sorted(count.items()))
    return f"报告已保存到 {file.relative_to(FOLDER.parent)}：{len(of_month)} 个订单（{summary}）。"


TOOLS = [search_clients, search_orders, generate_delivery_report]
