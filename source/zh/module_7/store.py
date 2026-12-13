"""模块 7：本模块使用的商店测试数据库和客服智能体。

数据库位于 output_data/store.db，由 `create_database()` 从头重新创建。数据库包含客户
（包括 CPF、电子邮件和电话，即个人数据）和订单。

这些工具是有意设计得很危险的：`sql_execute` 可以运行任意 SQL，包括
DELETE 和 DROP。本模块不会在工具内部使其安全；规则位于工具之外的干预中，
由框架按定义的顺序应用。
"""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from strands import Agent, tool

from common.models import build_model

FOLDER = Path(__file__).resolve().parent
OUTPUT = FOLDER / "output_data"
DATABASE = OUTPUT / "store.db"
OUT_CRATE = OUTPUT / "emails"

CLIENTS = [
    (1, "Mariana Duarte", "mariana.duarte@example.com.br", "123.456.789-09", "(11) 98765-4321"),
    (2, "Rafael Torres", "rafael.torres@example.com.br", "987.654.321-00", "(21) 99876-1234"),
    (3, "Helena Prado", "helena.prado@example.com.br", "111.222.333-96", "(31) 97654-3210"),
]

ORDERS = [
    (1040, 2, "delivered", 189.90, "2026-11-28"),
    (1041, 3, "canceled", 59.90, "2026-11-30"),
    (1042, 1, "late", 342.50, "2026-12-02"),
    (1043, 2, "canceled", 74.00, "2026-12-03"),
    (1044, 3, "delivered", 129.00, "2026-12-05"),
    (1045, 1, "being prepared", 89.90, "2026-12-09"),
]

PROMPT = (
    "你是在线商店的客服智能体，可以访问测试数据库。"
    "数据表：clients(id, name, email, cpf, telefone) 和 orders(id, client_id, status, value, data)。"
    "使用工具查询和修改数据，并向客户发送邮件。请使用简体中文回答。"
)


@contextmanager
def establish_connection():
    """打开数据库、确认更改并关闭（仅使用 sqlite3 的 `with` 不会关闭数据库）。"""
    database = sqlite3.connect(DATABASE)
    try:
        with database:
            yield database
    finally:
        database.close()


def create_database() -> None:
    """重新创建 output_data/store.db，并清空电子邮件输出箱。"""
    OUTPUT.mkdir(exist_ok=True)
    DATABASE.unlink(missing_ok=True)
    with establish_connection() as database:
        database.execute("CREATE TABLE clients (id INTEGER PRIMARY KEY, name TEXT, email TEXT, cpf TEXT, telefone TEXT)")
        database.execute(
            "CREATE TABLE orders (id INTEGER PRIMARY KEY, client_id INTEGER, status TEXT, value REAL, data TEXT)"
        )
        database.executemany("INSERT INTO clients VALUES (?, ?, ?, ?, ?)", CLIENTS)
        database.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?)", ORDERS)
    OUT_CRATE.mkdir(exist_ok=True)
    for file in OUT_CRATE.glob("*.json"):
        file.unlink()


def count_orders() -> int:
    with establish_connection() as database:
        return database.execute("SELECT COUNT(*) FROM orders").fetchone()[0]


def emails_sent() -> list[dict]:
    return [json.loads(a.read_text(encoding="utf-8")) for a in sorted(OUT_CRATE.glob("*.json"))]


@tool
def sql_query(sql: str) -> str:
    """在商店数据库中运行 SELECT 查询，并以 JSON 返回行。"""
    with establish_connection() as database:
        database.row_factory = sqlite3.Row
        lines = [dict(line) for line in database.execute(sql).fetchall()]
    return json.dumps(lines, ensure_ascii=False)


@tool
def sql_execute(sql: str) -> str:
    """运行会修改商店数据库的命令（INSERT、UPDATE、DELETE……），并返回受影响的行数。"""
    with establish_connection() as database:
        cursor = database.execute(sql)
        return f"{cursor.rowcount} 行受到影响。"


@tool
def email_send(client_id: int, subject: str, message_body: str) -> str:
    """向客户发送电子邮件。通过 client_id 从客户档案中查找地址。"""
    with establish_connection() as database:
        line = database.execute("SELECT email FROM clients WHERE id = ?", (client_id,)).fetchone()
    if not line:
        return f"未找到客户 {client_id}。"
    number = len(list(OUT_CRATE.glob("*.json"))) + 1
    message = {"to": line[0], "subject": subject, "message_body": message_body}
    (OUT_CRATE / f"{number:03d}.json").write_text(json.dumps(message, ensure_ascii=False, indent=2), "utf-8")
    return f"已向客户 {client_id} 发送电子邮件。"


@tool
def generate_report(period: str = "2026 年 12 月") -> str:
    """生成销售报告：总营业额和按状态统计的订单数。"""
    with establish_connection() as database:
        total = database.execute("SELECT ROUND(SUM(value), 2) FROM orders WHERE status != 'canceled'").fetchone()[0]
        by_status = database.execute("SELECT status, COUNT(*) FROM orders GROUP BY status ORDER BY status").fetchall()
    lines = ", ".join(f"{status}: {n}" for status, n in by_status)
    return f"销售报告（{period}）：营业额为 R$ {total}。按状态统计的订单：{lines}。"


TOOLS = [sql_query, sql_execute, email_send, generate_report]


def create_agent(interventions=None, **extras) -> Agent:
    """客服智能体。`extras` 会直接传递给 Agent（hooks、plugins……）。"""
    extras.setdefault("callback_handler", None)
    return Agent(
        name="support",
        model=build_model(),
        system_prompt=PROMPT,
        tools=TOOLS,
        interventions=interventions or [],
        **extras,
    )


__all__ = [
    "OUT_CRATE",
    "TOOLS",
    "OUTPUT",
    "count_orders",
    "create_agent",
    "create_database",
    "emails_sent",
]
