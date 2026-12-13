"""模块 3：虚构物流公司的 MCP 服务器，即实验中的“外部服务”。

它对商店一无所知：只认识追踪码。这是一个独立进程，通过 MCP 协议通信，
因此也可以使用其他语言编写，或运行在另一台机器上。

请在 source/zh 文件夹中运行。使用 stdio 时，智能体会自行启动服务器；无需运行任何程序。
使用 HTTP 时，请在终端中启动服务器并保持终端打开：
    python -m module_3.server_carrier --http
它运行在 http://127.0.0.1:8765/mcp
"""

import argparse
import asyncio
import json
from datetime import date
from pathlib import Path
from typing import Literal

from mcp.server.mcpserver import MCPServer

RECORDS = json.loads((Path(__file__).resolve().parent / "data" / "carrier.json").read_text(encoding="utf-8"))
TODAY = date.fromisoformat(RECORDS["today"])
TRACKING = RECORDS["trackings"]
DEADLINE_BY_STATE = {"SP": 2, "RJ": 3, "MG": 3, "PR": 3, "SC": 4, "RS": 4, "GO": 4, "BA": 5, "PE": 6, "CE": 6, "AM": 9}

host_server = MCPServer(
    name="carrier",
    instructions="查询包裹追踪信息并估算 Fast Carrier 的配送时限。",
)


@host_server.tool()
async def query_tracking(code: str, output_format: Literal["summarized", "detailed"] = "summarized") -> dict:
    """根据追踪码查询包裹状态。

    状态为“delivered”、“en_route”或“late”（预计配送日期已过）。
    “summarized”返回状态、预计日期和最后位置；“detailed”返回所有事件。

    Args:
        code: 追踪码，格式为 BR123456789LJ。
        output_format: 返回的详细程度。
    """
    await asyncio.sleep(0.3)  # 模拟真实服务的延迟
    code = code.strip().upper()
    if code not in TRACKING:
        raise ValueError(f"未找到代码 {code!r}。请确认其格式为 BR123456789LJ。")
    tracking = TRACKING[code]
    last = tracking["recorded_events"][-1]
    response_data = {
        "code": code,
        "situation": tracking["situation"],
        "delivery_forecast": tracking["delivery_forecast"],
        "last_location": last["local"],
        "last_event": f"{last['calendar_date']}: {last['description']}",
    }
    if tracking["situation"] == "late":
        response_data["days_late"] = (TODAY - date.fromisoformat(tracking["delivery_forecast"])).days
    if output_format == "detailed":
        response_data["recorded_events"] = tracking["recorded_events"]
    return response_data


@host_server.tool()
def estimate_deadline(uf_destination: str, weight_kg: float) -> dict:
    """估算从 Cajamar（SP）发出的配送时限，单位为工作日。

    Args:
        uf_destination: 目的州的缩写，例如“BA”。
        weight_kg: 包裹重量，单位为千克。超过 30 kg 时，时限增加 2 天。
    """
    uf = uf_destination.strip().upper()
    if uf not in DEADLINE_BY_STATE:
        raise ValueError(f"我们不配送到 {uf!r}。可配送的州：{', '.join(sorted(DEADLINE_BY_STATE))}。")
    day_count = DEADLINE_BY_STATE[uf] + (2 if weight_kg > 30 else 0)
    return {"uf_destination": uf, "business_days": day_count}


if __name__ == "__main__":
    arguments = argparse.ArgumentParser()
    arguments.add_argument("--http", action="store_true", help="使用 HTTP 而不是 stdio 提供服务")
    arguments.add_argument("--network_port", type=int, default=8765)
    options = arguments.parse_args()
    if options.http:
        host_server.run("streamable-http", host="127.0.0.1", port=options.network_port)
    else:
        host_server.run()
