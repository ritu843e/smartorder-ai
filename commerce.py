"""Mini commerce platform + OMS.

In a real project HCL Commerce / Adobe Commerce would own the catalog, cart and
pricing, and an OMS (Sterling, Fluent, Manhattan) would own orders and stock.
Here both are small Python functions, so you can see the whole flow.
"""
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).parent
DB_PATH = os.environ.get("DB_PATH", str(BASE / "smartorder.db"))
GST_RATE = 0.18  # demo value only; a real tax engine decides this
STATUS_FLOW = ["CONFIRMED", "PACKED", "SHIPPED", "DELIVERED"]
CITIES = ["Jaipur", "Pune"]


class OrderError(Exception):
    """A business rule was broken (bad quantity, no stock, ...)."""


def connect():
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    return con


def load_catalog():
    return json.loads((BASE / "data" / "products.json").read_text(encoding="utf-8"))


def init_db():
    """Create tables. Stock is copied from products.json only the first time."""
    con = connect()
    with con:
        con.execute("CREATE TABLE IF NOT EXISTS stock(sku TEXT, city TEXT, qty INTEGER, PRIMARY KEY(sku, city))")
        con.execute("CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT, customer TEXT, city TEXT,"
                    " status TEXT, total REAL, details TEXT, created TEXT)")
        for p in load_catalog():
            for city, qty in p["stock"].items():
                con.execute("INSERT OR IGNORE INTO stock VALUES (?,?,?)", (p["sku"], city, qty))
    con.close()


def products():
    """Catalog merged with live stock."""
    con = connect()
    rows = con.execute("SELECT * FROM stock").fetchall()
    con.close()
    live = {}
    for r in rows:
        live.setdefault(r["sku"], {})[r["city"]] = r["qty"]
    items = load_catalog()
    for p in items:
        p["stock"] = live.get(p["sku"], {})
        p["total_stock"] = sum(p["stock"].values())
    return items


def get_product(sku):
    return next((p for p in products() if p["sku"].lower() == str(sku).lower()), None)


def discount_rate(qty):
    if qty >= 100:
        return 0.10
    if qty >= 50:
        return 0.05
    return 0.0


def alternatives(product, qty):
    """Exception resolution: in-stock items from the same category, closest price first."""
    options = [p for p in products()
               if p["category"] == product["category"] and p["sku"] != product["sku"] and p["total_stock"] >= qty]
    options.sort(key=lambda p: abs(p["price"] - product["price"]))
    return [{"sku": p["sku"], "name": p["name"], "price": p["price"]} for p in options[:2]]


def allocate(product, qty, city):
    """Distributed order management: use the customer's city first, then others."""
    plan, remaining = [], qty
    for warehouse in sorted(product["stock"], key=lambda c: c != city):
        take = min(remaining, product["stock"][warehouse])
        if take > 0:
            plan.append({"warehouse": warehouse, "qty": take, "days": 2 if warehouse == city else 5})
            remaining -= take
    return plan


def quote(lines, city="Jaipur"):
    """Price a cart and report problems. Does NOT change anything."""
    if not isinstance(lines, list) or not lines:
        raise OrderError("The cart is empty.")
    wanted = {}
    for line in lines:
        try:
            sku, qty = str(line["sku"]), int(line["qty"])
        except (KeyError, TypeError, ValueError):
            raise OrderError("Each line needs a 'sku' and a whole-number 'qty'.")
        if qty <= 0 or qty > 10000:
            raise OrderError(f"Quantity for {sku} must be between 1 and 10000.")
        wanted[sku.upper()] = wanted.get(sku.upper(), 0) + qty

    result, subtotal = [], 0.0
    for sku, qty in wanted.items():
        p = get_product(sku)
        if not p:
            raise OrderError(f"Unknown product code {sku}.")
        rate = discount_rate(qty)
        amount = round(p["price"] * qty * (1 - rate), 2)
        item = {"sku": p["sku"], "name": p["name"], "qty": qty, "unit_price": p["price"],
                "discount_pct": int(rate * 100), "amount": amount, "ok": p["total_stock"] >= qty}
        if item["ok"]:
            item["fulfilment"] = allocate(p, qty, city)
        else:
            item["problem"] = f"Only {p['total_stock']} in stock, {qty} requested."
            item["alternatives"] = alternatives(p, qty)
        subtotal += amount
        result.append(item)
    tax = round(subtotal * GST_RATE, 2)
    return {"lines": result, "subtotal": round(subtotal, 2), "tax": tax,
            "total": round(subtotal + tax, 2), "can_order": all(i["ok"] for i in result)}


def create_order(customer, lines, city="Jaipur"):
    """Re-check price and stock on the server, then reserve stock and save the order."""
    customer = str(customer or "").strip()
    if not customer:
        raise OrderError("Customer name is required.")
    if city not in CITIES:
        raise OrderError(f"City must be one of {CITIES}.")
    q = quote(lines, city)
    if not q["can_order"]:
        raise OrderError("Some lines do not have enough stock. Fix them first.")
    con = connect()
    try:
        with con:  # one transaction: everything is saved, or nothing is
            for item in q["lines"]:
                for part in item["fulfilment"]:
                    cur = con.execute("UPDATE stock SET qty = qty - ? WHERE sku=? AND city=? AND qty >= ?",
                                      (part["qty"], item["sku"], part["warehouse"], part["qty"]))
                    if cur.rowcount != 1:
                        raise OrderError("Stock changed while ordering. Please try again.")
            cur = con.execute("INSERT INTO orders(customer, city, status, total, details, created) VALUES (?,?,?,?,?,?)",
                              (customer, city, STATUS_FLOW[0], q["total"], json.dumps(q["lines"]),
                               datetime.now(timezone.utc).isoformat(timespec="seconds")))
            order_id = cur.lastrowid
    finally:
        con.close()
    return get_order(order_id)


def _to_order(row):
    order = dict(row)
    order["lines"] = json.loads(order.pop("details"))
    order["order_no"] = f"SO-{1000 + order['id']}"
    return order


def get_order(order_id):
    con = connect()
    row = con.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    con.close()
    return _to_order(row) if row else None


def list_orders():
    con = connect()
    rows = con.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    con.close()
    return [_to_order(r) for r in rows]


def advance_order(order_id):
    """Pretend the warehouse finished the next step."""
    order = get_order(order_id)
    if not order:
        raise OrderError("Order not found.")
    step = STATUS_FLOW.index(order["status"])
    if step == len(STATUS_FLOW) - 1:
        raise OrderError("Order is already delivered.")
    con = connect()
    with con:
        con.execute("UPDATE orders SET status=? WHERE id=?", (STATUS_FLOW[step + 1], order_id))
    con.close()
    return get_order(order_id)
