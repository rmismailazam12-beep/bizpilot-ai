"""Tenant-scoped storage: SQLite fallback and PostgreSQL (Day 9)."""
from contextlib import contextmanager
from pathlib import Path
import json
import sqlite3
from .postgres import PostgresTarget,pg_transaction

SEED = Path(__file__).with_name("seed.json")
AS_OF = "2026-12-18"
SCHEMA = """
CREATE TABLE IF NOT EXISTS businesses (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, currency TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
    password_hash TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1))
);
CREATE TABLE IF NOT EXISTS memberships (
    user_id INTEGER PRIMARY KEY REFERENCES users(id), business_id INTEGER NOT NULL REFERENCES businesses(id),
    role TEXT NOT NULL CHECK(role IN ('owner','employee')), active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1))
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
    expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS customers (
    business_id INTEGER NOT NULL REFERENCES businesses(id), id INTEGER NOT NULL, name TEXT NOT NULL,
    PRIMARY KEY(business_id,id), UNIQUE(business_id,name)
);
CREATE TABLE IF NOT EXISTS products (
    business_id INTEGER NOT NULL REFERENCES businesses(id), id TEXT NOT NULL,
    name TEXT NOT NULL, category TEXT NOT NULL, sku TEXT NOT NULL,
    price INTEGER NOT NULL CHECK(price>=0), cost INTEGER NOT NULL CHECK(cost>=0),
    available INTEGER NOT NULL CHECK(available>=0), threshold INTEGER NOT NULL CHECK(threshold>=0), tone TEXT NOT NULL,
    PRIMARY KEY(business_id,id), UNIQUE(business_id,sku)
);
CREATE TABLE IF NOT EXISTS orders (
    business_id INTEGER NOT NULL REFERENCES businesses(id), seq INTEGER NOT NULL, id TEXT NOT NULL,
    day INTEGER NOT NULL CHECK(day>=0), customer_id INTEGER NOT NULL, product_id TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK(quantity>0), unit_price INTEGER NOT NULL CHECK(unit_price>=0),
    unit_cost INTEGER NOT NULL CHECK(unit_cost>=0),
    discount INTEGER NOT NULL CHECK(discount>=0 AND discount<=quantity*unit_price),
    status TEXT NOT NULL CHECK(status IN ('Completed','Processing','Returned','Cancelled')),
    is_demo_operation INTEGER NOT NULL DEFAULT 0 CHECK(is_demo_operation IN (0,1)),
    PRIMARY KEY(business_id,id), UNIQUE(business_id,seq),
    FOREIGN KEY(business_id,customer_id) REFERENCES customers(business_id,id),
    FOREIGN KEY(business_id,product_id) REFERENCES products(business_id,id)
);
CREATE INDEX IF NOT EXISTS orders_day ON orders(business_id,day);
CREATE INDEX IF NOT EXISTS orders_product ON orders(business_id,product_id);
CREATE TABLE IF NOT EXISTS operations (
    business_id INTEGER NOT NULL REFERENCES businesses(id), key TEXT NOT NULL,
    request TEXT NOT NULL, response TEXT NOT NULL, PRIMARY KEY(business_id,key)
);
CREATE TABLE IF NOT EXISTS stock_movements (
    id INTEGER PRIMARY KEY, business_id INTEGER NOT NULL REFERENCES businesses(id),
    product_id TEXT NOT NULL, order_id TEXT, delta INTEGER NOT NULL, reason TEXT NOT NULL,
    operation_key TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(business_id,operation_key),
    FOREIGN KEY(business_id,product_id) REFERENCES products(business_id,id),
    FOREIGN KEY(business_id,order_id) REFERENCES orders(business_id,id),
    FOREIGN KEY(business_id,operation_key) REFERENCES operations(business_id,key)
);
CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

class Conflict(Exception):
    pass

class Missing(Exception):
    pass

def connect(path:Path):
    con=sqlite3.connect(path,timeout=10,isolation_level=None)
    con.row_factory=sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con

@contextmanager
def transaction(path:Path,write=False,business_id=None):
    if isinstance(path,PostgresTarget):
        with pg_transaction(path,write,business_id) as con:
            yield con
        return
    con=connect(path)
    try:
        con.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield con
        con.commit()
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()

def seed_business(con,business_id,seed):
    customer_ids={n:i+1 for i,n in enumerate(seed["customers"])}
    con.executemany("INSERT INTO customers VALUES (?,?,?)",
                    [(business_id,i,n) for n,i in customer_ids.items()])
    for p in seed["products"]:
        con.execute("""INSERT INTO products VALUES
            (:business_id,:id,:name,:category,:sku,:price,:cost,:available,:threshold,:tone)""",
            {**p,"business_id":business_id})
        con.execute("INSERT INTO stock_movements(business_id,product_id,delta,reason) VALUES (?,?,?,?)",
                    (business_id,p["id"],p["available"],"opening snapshot"))
    for seq,o in enumerate(seed["orders"],1):
        con.execute("""INSERT INTO orders(business_id,seq,id,day,customer_id,product_id,quantity,unit_price,unit_cost,discount,status)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (business_id,seq,o["id"],o["day"],customer_ids[o["customer"]],o["productId"],o["quantity"],
             o["unitPrice"],o["unitCost"],o["discount"],o["status"]))

def initialize(path:Path):
    if isinstance(path,PostgresTarget):
        # PostgreSQL must be explicitly migrated first. Never create a fresh seed silently.
        with transaction(path) as con:
            role=con.execute("SELECT rolsuper,rolbypassrls FROM pg_roles WHERE rolname=current_user").fetchone()
            if role["rolsuper"] or role["rolbypassrls"]:
                raise RuntimeError("Run the API as the dedicated non-superuser, not postgres.")
            policies=con.execute("""SELECT COUNT(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                WHERE n.nspname='public' AND c.relrowsecurity AND c.relforcerowsecurity
                AND c.relname IN ('customers','products','orders','operations','stock_movements')""").fetchone()[0]
            if policies!=5:
                raise RuntimeError("PostgreSQL tenant safeguards missing. Verify the Day 9 migration.")
            row=con.execute("SELECT value FROM metadata WHERE key='day9_postgres'").fetchone()
            if not row or row[0]!="1":
                raise RuntimeError("PostgreSQL is not migrated; run app.migrate_postgres first.")
        return
    # Deliberately do not operate on a Day 6 schema or overwrite its local database.
    path.parent.mkdir(parents=True,exist_ok=True)
    con=connect(path)
    try:
        existing={r["name"] for r in con.execute("PRAGMA table_info(products)")}
        if existing and "business_id" not in existing:
            raise RuntimeError("Use a separate Day 7 database; Day 6 data is not migrated.")
        con.executescript(SCHEMA)
    finally:
        con.close()
    from .auth import hash_password,DEMO_ACCOUNTS
    with transaction(path,write=True) as con:
        if con.execute("SELECT 1 FROM metadata WHERE key='day7_seeded'").fetchone():
            return
        con.executemany("INSERT INTO businesses VALUES (?,?,?)",[(1,"Northline Outfitters","USD"),(2,"Harbor Studio","USD")])
        seed_business(con,1,json.loads(SEED.read_text(encoding="utf-8")))
        # Deliberately reuse local product IDs to exercise tenant-qualified joins.
        seed_business(con,2,{
            "customers":["Harbor Customer A","Harbor Customer B"],
            "products":[
                {"id":"P01","name":"Harbor Canvas Tote","category":"Accessories","sku":"HBR-TOTE-01","price":4200,"cost":1800,"available":24,"threshold":5,"tone":"sand"},
                {"id":"H02","name":"Harbor Ceramic Mug","category":"Home","sku":"HBR-MUG-02","price":2400,"cost":900,"available":6,"threshold":8,"tone":"sage"}
            ],
            "orders":[{"id":"HARBOR-001","day":0,"customer":"Harbor Customer A","productId":"P01","quantity":2,"unitPrice":4200,"unitCost":1800,"discount":0,"status":"Completed"},
                      {"id":"HARBOR-002","day":32,"customer":"Harbor Customer B","productId":"H02","quantity":1,"unitPrice":2400,"unitCost":900,"discount":0,"status":"Completed"}]
        })
        for i,(email,name,password,business_id,role) in enumerate(DEMO_ACCOUNTS,1):
            con.execute("INSERT INTO users(id,email,name,password_hash) VALUES (?,?,?,?)",(i,email,name,hash_password(password)))
            con.execute("INSERT INTO memberships(user_id,business_id,role) VALUES (?,?,?)",(i,business_id,role))
        con.execute("INSERT INTO metadata VALUES ('day7_seeded','1')")

def replay(con,business_id,key,request):
    old=con.execute("SELECT request,response FROM operations WHERE business_id=? AND key=?",(business_id,key)).fetchone()
    if old is None:
        return None
    if old["request"]!=request:
        raise Conflict("This operation key was already used for a different request.")
    return json.loads(old["response"])

def record(con,business_id,key,request,result,product_id,order_id,delta,reason):
    con.execute("INSERT INTO operations VALUES (?,?,?,?)",(business_id,key,request,json.dumps(result)))
    con.execute("""INSERT INTO stock_movements(business_id,product_id,order_id,delta,reason,operation_key)
        VALUES (?,?,?,?,?,?)""",(business_id,product_id,order_id,delta,reason,key))

def record_sale(path,business_id,key,product_id,customer_id,quantity):
    request=json.dumps(["sale",product_id,customer_id,quantity])
    with transaction(path,write=True,business_id=business_id) as con:
        previous=replay(con,business_id,key,request)
        if previous is not None:
            return previous
        p=con.execute("SELECT * FROM products WHERE business_id=? AND id=?",(business_id,product_id)).fetchone()
        if p is None:
            raise Missing("Product not found.")
        if not con.execute("SELECT 1 FROM customers WHERE business_id=? AND id=?",(business_id,customer_id)).fetchone():
            raise Missing("Customer not found.")
        changed=con.execute("""UPDATE products SET available=available-?
            WHERE business_id=? AND id=? AND available>=?""",(quantity,business_id,product_id,quantity)).rowcount
        if changed!=1:
            raise Conflict("Not enough stock for this sale.")
        seq=con.execute("SELECT COALESCE(MAX(seq),0)+1 FROM orders WHERE business_id=?",(business_id,)).fetchone()[0]
        # Include business ID in new order references; authorization never relies on secrecy of this ID.
        order_id=f"DEMO-{business_id}-{seq}"
        con.execute("""INSERT INTO orders(business_id,seq,id,day,customer_id,product_id,quantity,unit_price,unit_cost,discount,status,is_demo_operation)
            VALUES (?,?,?,0,?,?,?,?,?,0,'Completed',1)""",
            (business_id,seq,order_id,customer_id,product_id,quantity,p["price"],p["cost"]))
        result={"orderId":order_id,"status":"Completed","quantity":quantity,"total":quantity*p["price"]}
        record(con,business_id,key,request,result,product_id,order_id,-quantity,"demo sale")
        return result

def record_return(path,business_id,key,order_id):
    request=json.dumps(["return",order_id])
    with transaction(path,write=True,business_id=business_id) as con:
        previous=replay(con,business_id,key,request)
        if previous is not None:
            return previous
        o=con.execute("SELECT * FROM orders WHERE business_id=? AND id=?",(business_id,order_id)).fetchone()
        if o is None:
            raise Missing("Order not found.")
        if not o["is_demo_operation"] or o["status"]!="Completed":
            raise Conflict("Only a completed sale created in this demo can be returned once.")
        con.execute("UPDATE orders SET status='Returned' WHERE business_id=? AND id=?",(business_id,order_id))
        con.execute("UPDATE products SET available=available+? WHERE business_id=? AND id=?",(o["quantity"],business_id,o["product_id"]))
        result={"orderId":order_id,"status":"Returned","quantity":o["quantity"],"total":o["quantity"]*o["unit_price"]-o["discount"]}
        record(con,business_id,key,request,result,o["product_id"],order_id,o["quantity"],"demo resellable return")
        return result
