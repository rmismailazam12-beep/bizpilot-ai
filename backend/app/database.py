"""SQLite storage and atomic demo operations. No real customer or payment data."""
from contextlib import contextmanager
from pathlib import Path
import json
import sqlite3

SEED = Path(__file__).with_name("seed.json")
AS_OF = "2026-12-18"
SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL
);
CREATE TABLE IF NOT EXISTS products (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
    sku TEXT UNIQUE NOT NULL, price INTEGER NOT NULL CHECK(price>=0),
    cost INTEGER NOT NULL CHECK(cost>=0),
    available INTEGER NOT NULL CHECK(available>=0),
    threshold INTEGER NOT NULL CHECK(threshold>=0), tone TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
    seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL,
    day INTEGER NOT NULL CHECK(day>=0), customer_id INTEGER NOT NULL REFERENCES customers(id),
    product_id TEXT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK(quantity>0),
    unit_price INTEGER NOT NULL CHECK(unit_price>=0),
    unit_cost INTEGER NOT NULL CHECK(unit_cost>=0),
    discount INTEGER NOT NULL CHECK(discount>=0 AND discount<=quantity*unit_price),
    status TEXT NOT NULL CHECK(status IN ('Completed','Processing','Returned','Cancelled')),
    is_demo_operation INTEGER NOT NULL DEFAULT 0 CHECK(is_demo_operation IN (0,1))
);
CREATE INDEX IF NOT EXISTS orders_day ON orders(day);
CREATE INDEX IF NOT EXISTS orders_product ON orders(product_id);
CREATE TABLE IF NOT EXISTS operations (
    key TEXT PRIMARY KEY, request TEXT NOT NULL, response TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS stock_movements (
    id INTEGER PRIMARY KEY, product_id TEXT NOT NULL REFERENCES products(id),
    order_id TEXT REFERENCES orders(id), delta INTEGER NOT NULL, reason TEXT NOT NULL,
    operation_key TEXT UNIQUE REFERENCES operations(key), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

class Conflict(Exception):
    pass

class Missing(Exception):
    pass

def connect(path: Path):
    con = sqlite3.connect(path, timeout=10, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con

@contextmanager
def transaction(path: Path, write=False):
    con = connect(path)
    try:
        con.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield con
        con.commit()
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()

def initialize(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    con = connect(path)
    try:
        con.executescript(SCHEMA)
    finally:
        con.close()
    with transaction(path, write=True) as con:
        if con.execute("SELECT 1 FROM metadata WHERE key='seeded'").fetchone():
            return
        seed = json.loads(SEED.read_text(encoding="utf-8"))
        con.executemany("INSERT INTO customers(name) VALUES (?)", [(n,) for n in seed["customers"]])
        customer_ids = {r["name"]: r["id"] for r in con.execute("SELECT * FROM customers")}
        for p in seed["products"]:
            con.execute("""INSERT INTO products VALUES
                (:id,:name,:category,:sku,:price,:cost,:available,:threshold,:tone)""", p)
            con.execute("INSERT INTO stock_movements(product_id,delta,reason) VALUES (?,?,?)",
                        (p["id"], p["available"], "opening snapshot"))
        for o in seed["orders"]:
            con.execute("""INSERT INTO orders(id,day,customer_id,product_id,quantity,unit_price,unit_cost,discount,status)
                VALUES (?,?,?,?,?,?,?,?,?)""",
                (o["id"], o["day"], customer_ids[o["customer"]], o["productId"], o["quantity"],
                 o["unitPrice"], o["unitCost"], o["discount"], o["status"]))
        con.execute("INSERT INTO metadata VALUES ('seeded','1')")

def replay(con, key, request):
    old = con.execute("SELECT request,response FROM operations WHERE key=?", (key,)).fetchone()
    if old is None:
        return None
    if old["request"] != request:
        raise Conflict("This operation key was already used for a different request.")
    return json.loads(old["response"])

def record(con, key, request, result, product_id, order_id, delta, reason):
    con.execute("INSERT INTO operations VALUES (?,?,?)", (key, request, json.dumps(result)))
    con.execute("""INSERT INTO stock_movements(product_id,order_id,delta,reason,operation_key)
        VALUES (?,?,?,?,?)""", (product_id, order_id, delta, reason, key))

def record_sale(path, key, product_id, customer_id, quantity):
    """One fully completed fictional sale; deduct, insert and record in one transaction."""
    request = json.dumps(["sale", product_id, customer_id, quantity])
    with transaction(path, write=True) as con:
        previous = replay(con, key, request)
        if previous is not None:
            return previous
        p = con.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if p is None:
            raise Missing("Product not found.")
        if not con.execute("SELECT 1 FROM customers WHERE id=?", (customer_id,)).fetchone():
            raise Missing("Customer not found.")
        changed = con.execute("""UPDATE products SET available=available-?
            WHERE id=? AND available>=?""", (quantity, product_id, quantity)).rowcount
        if changed != 1:
            raise Conflict("Not enough stock for this sale.")
        next_number = con.execute("SELECT COALESCE(MAX(seq),0)+1 FROM orders").fetchone()[0]
        order_id = f"DEMO-{next_number}"
        con.execute("""INSERT INTO orders(id,day,customer_id,product_id,quantity,unit_price,unit_cost,discount,status,is_demo_operation)
            VALUES (?,0,?,?,?,?,?,0,'Completed',1)""",
            (order_id, customer_id, product_id, quantity, p["price"], p["cost"]))
        result = {"orderId":order_id, "status":"Completed", "quantity":quantity,
                  "total":quantity*p["price"]}
        record(con, key, request, result, product_id, order_id, -quantity, "demo sale")
        return result

def record_return(path, key, order_id):
    """A full same-demo-day return of a newly recorded sale, assumed resellable."""
    request = json.dumps(["return", order_id])
    with transaction(path, write=True) as con:
        previous = replay(con, key, request)
        if previous is not None:
            return previous
        o = con.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        if o is None:
            raise Missing("Order not found.")
        if not o["is_demo_operation"] or o["status"] != "Completed":
            raise Conflict("Only a completed sale created in this demo can be returned once.")
        con.execute("UPDATE orders SET status='Returned' WHERE id=?", (order_id,))
        con.execute("UPDATE products SET available=available+? WHERE id=?",
                    (o["quantity"], o["product_id"]))
        result = {"orderId":order_id, "status":"Returned", "quantity":o["quantity"],
                  "total":o["quantity"]*o["unit_price"]-o["discount"]}
        record(con, key, request, result, o["product_id"], order_id, o["quantity"], "demo resellable return")
        return result
