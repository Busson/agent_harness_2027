"""Module 7: the store's test database and the customer service agent used in the module.

The database is an SQLite database in output_data/store.db, recreated from scratch by `create_database()`. It contains customers
(with CPF, email, and phone—in other words, personal data) and orders.

The tools are deliberately dangerous: `sql_execute` runs any SQL, including
DELETE and DROP. The module does not make them safe internally; the rules remain outside them, in
the interventions, where the framework applies them in a defined order.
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
    "You are the customer service agent for an online store, with access to the test database. "
    "Tables: clients(id, name, email, cpf, telefone) and orders(id, client_id, status, value, data). "
    "Use the tools to query and modify data and write to customers. Respond in English."
)


@contextmanager
def establish_connection():
    """Opens the database, commits changes, and closes it (sqlite3's `with` alone does not close it)."""
    database = sqlite3.connect(DATABASE)
    try:
        with database:
            yield database
    finally:
        database.close()


def create_database() -> None:
    """Recreates output_data/store.db and empties the email outbox."""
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
    """Runs a SELECT query on the store database and returns the rows as JSON."""
    with establish_connection() as database:
        database.row_factory = sqlite3.Row
        lines = [dict(line) for line in database.execute(sql).fetchall()]
    return json.dumps(lines, ensure_ascii=False)


@tool
def sql_execute(sql: str) -> str:
    """Runs a command that modifies the store database (INSERT, UPDATE, DELETE...) and reports how many rows changed."""
    with establish_connection() as database:
        cursor = database.execute(sql)
        return f"{cursor.rowcount} row(s) affected."


@tool
def email_send(client_id: int, subject: str, message_body: str) -> str:
    """Sends an email to a customer. The address is retrieved from the customer record using client_id."""
    with establish_connection() as database:
        line = database.execute("SELECT email FROM clients WHERE id = ?", (client_id,)).fetchone()
    if not line:
        return f"Customer {client_id} not found."
    number = len(list(OUT_CRATE.glob("*.json"))) + 1
    message = {"to": line[0], "subject": subject, "message_body": message_body}
    (OUT_CRATE / f"{number:03d}.json").write_text(json.dumps(message, ensure_ascii=False, indent=2), "utf-8")
    return f"Email sent to customer {client_id}."


@tool
def generate_report(period: str = "December 2026") -> str:
    """Generates the sales report: total revenue and orders by status."""
    with establish_connection() as database:
        total = database.execute("SELECT ROUND(SUM(value), 2) FROM orders WHERE status != 'canceled'").fetchone()[0]
        by_status = database.execute("SELECT status, COUNT(*) FROM orders GROUP BY status ORDER BY status").fetchall()
    lines = ", ".join(f"{status}: {n}" for status, n in by_status)
    return f"Sales report ({period}): revenue R$ {total}. Orders by status: {lines}."


TOOLS = [sql_query, sql_execute, email_send, generate_report]


def create_agent(interventions=None, **extras) -> Agent:
    """The customer service agent. `extras` goes directly to Agent (hooks, plugins...)."""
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
