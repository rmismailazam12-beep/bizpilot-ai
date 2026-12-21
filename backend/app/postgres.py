"""Small PostgreSQL adapter for the demo's fixed, parameterized SQL queries."""
from dataclasses import dataclass
from decimal import Decimal
from contextlib import contextmanager
import os
import psycopg
from psycopg.rows import dict_row

@dataclass(frozen=True)
class PostgresTarget:
    # All normal connection settings use libpq environment variables.
    database: str = "bizpilot"
    user: str = "bizpilot_app"
    host: str = "127.0.0.1"
    port: int = 5432

def target_from_env():
    return PostgresTarget(database=os.environ.get("PGDATABASE","bizpilot"),
                          user=os.environ.get("PGUSER","bizpilot_app"),
                          host=os.environ.get("PGHOST","127.0.0.1"),
                          port=int(os.environ.get("PGPORT","5432")))

def connect_pg(target):
    # Credentials are provided through PGPASSWORD (or libpq password file).
    # Never expose the connection string or exception detail to the browser.
    return psycopg.connect(dbname=target.database, user=target.user, host=target.host,
                           port=target.port, connect_timeout=5, row_factory=dict_row,
                           options="-c search_path=public -c statement_timeout=15000 -c lock_timeout=8000")

class Row(dict):
    def __getitem__(self, key):
        if isinstance(key,int):
            return tuple(self.values())[key]
        return super().__getitem__(key)

def convert(row):
    if row is None:
        return None
    # All monetary and quantity fields are integral; PostgreSQL SUM(bigint) is numeric.
    return Row((k,int(v) if isinstance(v,Decimal) and v==v.to_integral_value() else v) for k,v in row.items())

class Cursor:
    def __init__(self, cursor):
        self.cursor=cursor
    @property
    def rowcount(self):
        return self.cursor.rowcount
    def fetchone(self):
        return convert(self.cursor.fetchone())
    def fetchall(self):
        return [convert(r) for r in self.cursor.fetchall()]
    def __iter__(self):
        return (convert(r) for r in self.cursor)

class Connection:
    def __init__(self, raw):
        self.raw=raw
    def execute(self, sql, params=None):
        # Only fixed application SQL uses this adapter. No user-controlled SQL text.
        if params is None:
            return Cursor(self.raw.execute(sql))
        return Cursor(self.raw.execute(sql.replace("?", "%s"),params))

@contextmanager
def pg_transaction(target, write=False, business_id=None):
    with connect_pg(target) as raw:
        con=Connection(raw)
        if not write:
            con.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        else:
            con.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        if business_id is not None:
            con.execute("SELECT set_config('bizpilot.business_id', ?, true)", (str(int(business_id)),))
            if write:
                # One lock per tenant, before idempotency lookup and order sequence allocation.
                # Different tenants can proceed concurrently; same tenant writes serialize.
                con.execute("SELECT id FROM businesses WHERE id=? FOR UPDATE",(business_id,)).fetchone()
        yield con
        # psycopg context commits on success, rolls back on exception, and closes.
