"""Opt-in real PostgreSQL integration tests. Uses newly generated disposable DBs only."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch
import os
import secrets
import unittest
import uuid
import psycopg
from psycopg import sql
from fastapi.testclient import TestClient
from app.database import initialize, transaction, record_sale, record_return, Conflict
from app.main import create_app
from app.reporting import dashboard
from app.assistant import ask
from app.migrate_postgres import migrate
from app.postgres import PostgresTarget, connect_pg

ENABLED=os.environ.get("BIZPILOT_PG_TEST")=="1"
ORIGIN={"Origin":"http://127.0.0.1:5173"}
OWNER={"email":"owner@northline.example","password":"NorthlineDemo7!"}
EMP={"email":"employee@northline.example","password":"EmployeeDemo7!"}
HARBOR={"email":"owner@harbor.example","password":"HarborDemo7!"}

@unittest.skipUnless(ENABLED,"Opt-in real PostgreSQL tests; see Day 9 guide.")
class PostgreSQLTests(unittest.TestCase):
    @classmethod
    @contextmanager
    def admin(cls):
        with psycopg.connect(host="127.0.0.1",port=cls.port,dbname="postgres",user="postgres",
                             password=os.environ.get("PGTEST_ADMIN_PASSWORD",""),connect_timeout=5,autocommit=True) as con:
            yield con
    @classmethod
    def setUpClass(cls):
        cls.port=int(os.environ.get("PGPORT","5432"))
        cls.role="bp_test_"+uuid.uuid4().hex
        cls.secret=secrets.token_urlsafe(24)
        with cls.admin() as con:
            con.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS PASSWORD {}")
                        .format(sql.Identifier(cls.role),sql.Literal(cls.secret)))
        cls.addClassCleanup(cls.drop_role)
        cls.tmp=TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.template=Path(cls.tmp.name)/"template.sqlite3"
        initialize(cls.template)
        # Replicate real user data changed since the seed, including an idempotency record.
        order=record_sale(cls.template,1,"saved-demo-sale","P01",1,2)
        record_return(cls.template,1,"saved-demo-return",order["orderId"])
        record_sale(cls.template,1,"saved-sale-active","P01",1,2)
    @classmethod
    def drop_role(cls):
        with cls.admin() as con:
            con.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(cls.role)))
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.source=Path(self.temp.name)/"source.sqlite3"
        copyfile(self.template,self.source)
        self.database="bp_test_"+uuid.uuid4().hex
        self.target=PostgresTarget(database=self.database,user=self.role,port=self.port)
        with self.admin() as con:
            con.execute(sql.SQL("CREATE DATABASE {} OWNER {}").format(sql.Identifier(self.database),sql.Identifier(self.role)))
        self.addCleanup(self.drop_db)
        self.env=patch.dict(os.environ,{"PGPASSWORD":self.secret})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.backup,self.counts=migrate(self.source,self.target)
    def drop_db(self):
        # Only this test's freshly created, random name; never a user's database.
        with self.admin() as con:
            con.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(self.database)))
    def available(self,tenant=1,product="P01"):
        with transaction(self.target,business_id=tenant) as con:
            return con.execute("SELECT available FROM products WHERE id=?",(product,)).fetchone()[0]

    def test_migration_parity_and_no_source_writes(self):
        self.assertEqual(self.source.read_bytes(),self.template.read_bytes())
        self.assertTrue(self.backup.is_file())
        for tenant in (1,2):
            for days in (7,30,90):
                self.assertEqual(dashboard(self.source,tenant,days),dashboard(self.target,tenant,days))
                self.assertEqual(ask(self.source,tenant,days,"Summarize my business","local"),
                                 ask(self.target,tenant,days,"Summarize my business","local"))
        self.assertEqual(self.counts["sessions"],0)
        before=self.available()
        replay=record_sale(self.target,1,"saved-sale-active","P01",1,2)
        self.assertEqual(replay["status"],"Completed")
        self.assertEqual(self.available(),before)
        self.assertEqual(dashboard(self.backup,1,30),dashboard(self.source,1,30))
    def test_repeat_migration_rejects_nonempty_target(self):
        old=dashboard(self.target,1,30)
        with self.assertRaisesRegex(RuntimeError,"not empty"):
            migrate(self.source,self.target)
        self.assertEqual(old,dashboard(self.target,1,30))
    def test_rls_fail_closed_scoped_reads_and_cross_writes(self):
        with transaction(self.target) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM products").fetchone()[0],0)
        for tenant in (1,2):
            with transaction(self.target,business_id=tenant) as con:
                # No WHERE clause: mandatory row-level isolation.
                rows=con.execute("SELECT DISTINCT business_id FROM products").fetchall()
                self.assertEqual([r["business_id"] for r in rows],[tenant])
            with transaction(self.target,write=True,business_id=tenant) as con:
                self.assertEqual(con.execute("UPDATE products SET available=0 WHERE business_id=?",(3-tenant,)).rowcount,0)
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            with transaction(self.target,write=True,business_id=1) as con:
                con.execute("INSERT INTO customers VALUES (2,999,'forbidden')")
        with self.assertRaises(psycopg.errors.ReadOnlySqlTransaction):
            with transaction(self.target,business_id=1) as con:
                con.execute("UPDATE products SET available=0")
    def test_api_sessions_reports_roles_and_health(self):
        for creds,tenant in ((OWNER,1),(HARBOR,2),(EMP,1)):
            with TestClient(create_app(self.target),headers=ORIGIN) as client:
                self.assertEqual(client.get("/api/health").json()["database"],"postgresql")
                self.assertEqual(client.get("/api/dashboard").status_code,401)
                user=client.post("/api/auth/login",json=creds)
                self.assertEqual(user.status_code,200,user.text)
                self.assertEqual(user.json()["businessId"],tenant)
                if creds==EMP:
                    self.assertEqual(client.get("/api/dashboard").status_code,403)
                    self.assertEqual(client.post("/api/assistant/ask",json={"question":"sales"}).status_code,403)
                else:
                    self.assertEqual(client.get("/api/dashboard").json(),dashboard(self.source,tenant,30))
                    r=client.post("/api/assistant/ask",json={"question":"sales"})
                    self.assertEqual(r.status_code,200,r.text)
        # Identity/response casing and authorization are exercised through the real API.
    def run_parallel(self, fn):
        gate=Barrier(2,timeout=12)
        def attempt(n):
            gate.wait()
            try:
                return fn(n)
            except Conflict:
                return "conflict"
        with ThreadPoolExecutor(max_workers=2) as pool:
            return list(pool.map(attempt,[1,2]))
    def test_concurrent_last_stock_sale(self):
        self.assertEqual(self.available(product="P03"),9)
        results=self.run_parallel(lambda n:record_sale(self.target,1,f"pg-race-{n}","P03",1,9))
        self.assertEqual(sum(r=="conflict" for r in results),1)
        self.assertEqual(self.available(product="P03"),0)
    def test_parallel_idempotency_and_independent_tenants(self):
        before=self.available()
        results=self.run_parallel(lambda n:record_sale(self.target,1,"pg-repeat-key","P01",1,3))
        self.assertEqual(results[0],results[1])
        self.assertEqual(self.available(),before-3)
        harbor_before=self.available(tenant=2)
        record_sale(self.target,2,"pg-repeat-key","P01",1,1)
        self.assertEqual(self.available(tenant=2),harbor_before-1)
        self.assertEqual(self.available(),before-3)
    def test_concurrent_returns_once(self):
        before=self.available()
        sale=record_sale(self.target,1,"pg-return-sale","P01",1,2)
        results=self.run_parallel(lambda n:record_return(self.target,1,f"pg-return-{n}",sale["orderId"]))
        self.assertEqual(sum(r=="conflict" for r in results),1)
        self.assertEqual(self.available(),before)
    def test_transaction_rollback_and_movement_sequence(self):
        before=dashboard(self.target,1,30)
        with transaction(self.target,write=True) as con:
            con.execute("ALTER TABLE stock_movements ADD CONSTRAINT reject_test_sales CHECK (reason <> 'demo sale') NOT VALID")
        with self.assertRaises(psycopg.errors.CheckViolation):
            record_sale(self.target,1,"pg-rollback-01","P01",1,3)
        self.assertEqual(dashboard(self.target,1,30),before)
        with transaction(self.target,write=True) as con:
            con.execute("ALTER TABLE stock_movements DROP CONSTRAINT reject_test_sales")
        record_sale(self.target,1,"pg-rollback-01","P01",1,3)
        with transaction(self.target,business_id=1) as con:
            self.assertTrue(all(r["available"]==r["movement_total"] for r in con.execute(
                """SELECT p.id,p.available,SUM(m.delta) movement_total FROM products p JOIN stock_movements m
                    ON p.business_id=m.business_id AND p.id=m.product_id GROUP BY p.business_id,p.id,p.available""")))
