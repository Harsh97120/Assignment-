"""db.py: SQLite storage, indexing, search, flags, and suggested replies for Part C."""

import csv
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "support.db"
DEFAULT_REF_NOW = datetime(2026, 12, 12, 18, 0, 0)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    customer_phone TEXT NOT NULL,
    customer_name TEXT NOT NULL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL,
    courier TEXT,
    awb TEXT,
    pincode TEXT,
    items TEXT,
    total INTEGER
);

CREATE TABLE IF NOT EXISTS tickets (
    ticket_id TEXT PRIMARY KEY,
    customer_phone TEXT NOT NULL,
    created_at TEXT NOT NULL,
    channel TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL,
    sent_reply TEXT,
    resolved_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_orders_phone ON orders(customer_phone, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_orders_awb ON orders(awb);
CREATE INDEX IF NOT EXISTS idx_tickets_phone_status ON tickets(customer_phone, status);
"""


def get_connection(db_path=None):
    path = str(db_path or DEFAULT_DB_PATH)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn, orders_csv=None, tickets_csv=None, force_reload=False):
    conn.executescript(SCHEMA_SQL)
    existing = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    if existing > 0 and not force_reload:
        return

    conn.execute("DELETE FROM orders")
    conn.execute("DELETE FROM tickets")

    o_path = Path(orders_csv or (BASE_DIR / "orders.csv"))
    with open(o_path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    conn.executemany(
        """
        INSERT INTO orders (order_id, customer_phone, customer_name, created_at, status, courier, awb, pincode, items, total)
        VALUES (:order_id, :customer_phone, :customer_name, :created_at, :status, :courier, :awb, :pincode, :items, :total)
        """,
        rows,
    )

    t_path = Path(tickets_csv or (BASE_DIR / "tickets.csv"))
    with open(t_path, encoding="utf-8") as f:
        t_rows = list(csv.DictReader(f))
    conn.executemany(
        """
        INSERT INTO tickets (ticket_id, customer_phone, created_at, channel, message, status)
        VALUES (:ticket_id, :customer_phone, :created_at, :channel, :message, :status)
        """,
        t_rows,
    )
    conn.commit()


def is_order_delayed(order, as_of=None):
    if order["status"] != "shipped":
        return False
    ref = as_of or DEFAULT_REF_NOW
    created = datetime.fromisoformat(order["created_at"])
    return (ref - created) > timedelta(days=7)


def suggested_reply(order):
    if not order:
        return (
            "Hi! Thanks for reaching out to Daily Brew. We couldn't locate an order "
            "linked to this phone number—could you please share your Order ID (e.g., DB10231)?"
        )
    name = order["customer_name"].split()[0]
    oid = order["order_id"]
    status = order["status"]
    if status == "packed":
        return (
            f"Hi {name}, your order {oid} ({order['items']}) is packed and ready for dispatch! "
            "It will be picked up by our courier partner within 24 hours, and you'll receive your AWB tracking link via SMS."
        )
    if status == "shipped":
        courier = order["courier"] or "our courier partner"
        awb = order["awb"] or "pending"
        extra = (
            " Since it has been in transit for over 7 days, we are escalating this to the courier on priority."
            if is_order_delayed(order)
            else ""
        )
        return (
            f"Hi {name}, your order {oid} was shipped via {courier} (AWB: {awb}). "
            f"Typical delivery takes 3–7 business days.{extra}"
        )
    if status == "delivered":
        return (
            f"Hi {name}, your order {oid} ({order['items']}) shows as delivered via {order['courier']} "
            f"(AWB: {order['awb']}). If you haven't received it or need help, please reply here and we'll look into it right away."
        )
    if status == "returned":
        return (
            f"Hi {name}, your order {oid} ({order['items']}) was marked as returned by {order['courier']} "
            f"(AWB: {order['awb']}). Would you prefer a full refund or a free reshipment? Please confirm your address."
        )
    return f"Hi {name}, we're checking the latest update on your order {oid} and will get back to you shortly."


def search_orders(conn, query, as_of=None):
    """Look up by phone, order_id, or AWB and return all of that customer's orders, newest first."""
    q = (query or "").strip()
    if not q:
        return {"query": q, "matched_phones": [], "orders": [], "open_tickets": 0}

    q_upper = q.upper()
    direct_matches = conn.execute(
        """
        SELECT DISTINCT customer_phone, order_id
        FROM orders
        WHERE customer_phone = ? OR UPPER(order_id) = ? OR UPPER(awb) = ?
        """,
        (q, q_upper, q_upper),
    ).fetchall()

    if not direct_matches:
        return {"query": q, "matched_phones": [], "orders": [], "open_tickets": 0}

    phones = sorted({row["customer_phone"] for row in direct_matches})
    matched_ids = {row["order_id"] for row in direct_matches}
    placeholders = ",".join("?" for _ in phones)

    rows = conn.execute(
        f"""
        SELECT * FROM orders
        WHERE customer_phone IN ({placeholders})
        ORDER BY created_at DESC
        """,
        phones,
    ).fetchall()

    open_count = conn.execute(
        f"""
        SELECT COUNT(*) FROM tickets
        WHERE customer_phone IN ({placeholders}) AND status = 'open'
        """,
        phones,
    ).fetchone()[0]

    orders = []
    for r in rows:
        item = dict(r)
        item["is_delayed"] = is_order_delayed(item, as_of=as_of)
        item["is_direct_match"] = item["order_id"] in matched_ids
        orders.append(item)

    return {
        "query": q,
        "matched_phones": phones,
        "orders": orders,
        "open_tickets": open_count,
        "multi_open_tickets": open_count > 1,
    }


def get_open_tickets(conn, as_of=None):
    ticket_rows = conn.execute(
        """
        SELECT * FROM tickets
        WHERE status = 'open'
        ORDER BY created_at DESC
        """
    ).fetchall()

    counts = dict(
        conn.execute(
            "SELECT customer_phone, COUNT(*) FROM tickets WHERE status = 'open' GROUP BY customer_phone"
        ).fetchall()
    )

    result = []
    for t in ticket_rows:
        t_dict = dict(t)
        latest_order_row = conn.execute(
            """
            SELECT * FROM orders
            WHERE customer_phone = ?
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (t_dict["customer_phone"],),
        ).fetchone()
        latest_order = dict(latest_order_row) if latest_order_row else None
        if latest_order:
            latest_order["is_delayed"] = is_order_delayed(latest_order, as_of=as_of)

        open_cnt = counts.get(t_dict["customer_phone"], 1)
        t_dict["latest_order"] = latest_order
        t_dict["suggested_reply"] = suggested_reply(latest_order)
        t_dict["open_ticket_count"] = open_cnt
        t_dict["multi_open_tickets"] = open_cnt > 1
        t_dict["is_delayed"] = bool(latest_order and latest_order["is_delayed"])
        result.append(t_dict)
    return result


def get_flags(conn, as_of=None):
    ref = as_of or DEFAULT_REF_NOW
    cutoff = (ref - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S")
    delayed = [
        dict(r)
        for r in conn.execute(
            """
            SELECT * FROM orders
            WHERE status = 'shipped' AND created_at < ?
            ORDER BY created_at ASC
            """,
            (cutoff,),
        ).fetchall()
    ]
    multi_ticket_customers = [
        dict(r)
        for r in conn.execute(
            """
            SELECT customer_phone, COUNT(*) AS open_count
            FROM tickets
            WHERE status = 'open'
            GROUP BY customer_phone
            HAVING COUNT(*) > 1
            ORDER BY open_count DESC
            """
        ).fetchall()
    ]
    total_orders = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    total_open_tickets = conn.execute("SELECT COUNT(*) FROM tickets WHERE status = 'open'").fetchone()[0]
    return {
        "total_orders": total_orders,
        "total_open_tickets": total_open_tickets,
        "delayed_shipments_count": len(delayed),
        "delayed_shipments": delayed,
        "multi_ticket_customers_count": len(multi_ticket_customers),
        "multi_ticket_customers": multi_ticket_customers,
    }


def resolve_ticket(conn, ticket_id, reply_text):
    now_str = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    cur = conn.execute(
        """
        UPDATE tickets
        SET status = 'resolved', sent_reply = ?, resolved_at = ?
        WHERE ticket_id = ?
        """,
        (reply_text, now_str, ticket_id),
    )
    conn.commit()
    return cur.rowcount > 0
