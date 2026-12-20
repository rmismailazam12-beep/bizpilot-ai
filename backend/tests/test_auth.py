"""Authentication, session, role and tenant boundary regression tests."""
from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copyfile
from contextlib import contextmanager, closing
import sqlite3
import time
import unittest
from fastapi.testclient import TestClient
from app.main import create_app
from app.database import initialize,transaction
from app.auth import COOKIE_NAME,hash_password,verify_password,digest_token

ORIGIN={"Origin":"http://127.0.0.1:5173"}
NORTH={"email":"owner@northline.example","password":"NorthlineDemo7!"}
EMP={"email":"employee@northline.example","password":"EmployeeDemo7!"}
HARBOR={"email":"owner@harbor.example","password":"HarborDemo7!"}
HARBOR_EMP={"email":"employee@harbor.example","password":"HarborEmployee7!"}
SALE={"product_id":"P01","customer_id":1,"quantity":2,"operation_key":"test-day7-sale"}

class AuthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=TemporaryDirectory()
        cls.template=Path(cls.tmp.name)/"seed.sqlite3"
        initialize(cls.template)
    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
    def setUp(self):
        self.tmpcase=TemporaryDirectory()
        self.path=Path(self.tmpcase.name)/"test.sqlite3"
        copyfile(self.template,self.path)
    def tearDown(self):
        self.tmpcase.cleanup()

    @contextmanager
    def client(self,credentials=None):
        with TestClient(create_app(self.path),headers=ORIGIN) as client:
            if credentials:
                self.assertEqual(client.post("/api/auth/login",json=credentials).status_code,200)
            yield client

    def test_password_hash_salted_and_verified(self):
        password="TestOnlyPassword7!"
        h1,h2=hash_password(password),hash_password(password)
        self.assertNotEqual(h1,h2)
        self.assertNotIn(password,h1)
        self.assertTrue(verify_password(password,h1))
        self.assertFalse(verify_password("wrong",h1))
        with transaction(self.path) as con:
            hashes=[r["password_hash"] for r in con.execute("SELECT password_hash FROM users")]
        self.assertEqual(len(set(hashes)),4)
        self.assertTrue(all(h.startswith("scrypt$") for h in hashes))

    def test_anonymous_requests_denied(self):
        with self.client() as c:
            self.assertEqual(c.get("/api/me").status_code,401)
            self.assertEqual(c.get("/api/dashboard").status_code,401)
            self.assertEqual(c.get("/api/inventory").status_code,401)
            self.assertEqual(c.post("/api/demo/sales",json=SALE).status_code,401)
            self.assertEqual(c.post("/api/demo/sales/DEMO-1-1021/return",json={"operation_key":"anonymous-return"}).status_code,401)

    def test_invalid_credentials_generic_and_no_session(self):
        with self.client() as c:
            a=c.post("/api/auth/login",json={**NORTH,"password":"wrong"})
            b=c.post("/api/auth/login",json={"email":"nonexistent@example.com","password":"wrong"})
            self.assertEqual(a.status_code,401)
            self.assertEqual(a.json(),b.json())
            self.assertNotIn(COOKIE_NAME,c.cookies)
            self.assertEqual(c.get("/api/me").status_code,401)

    def test_login_cookie_and_token_digest(self):
        with self.client() as c:
            r=c.post("/api/auth/login",json=NORTH)
            self.assertEqual(r.status_code,200)
            header=r.headers["set-cookie"].lower()
            self.assertIn("httponly",header)
            self.assertIn("samesite=strict",header)
            self.assertEqual(r.headers["cache-control"],"no-store")
            token=c.cookies.get(COOKIE_NAME)
            self.assertNotIn(token,r.text)
            with transaction(self.path) as con:
                stored=con.execute("SELECT token_hash FROM sessions").fetchone()[0]
            self.assertEqual(stored,digest_token(token))
            self.assertNotEqual(stored,token)
            self.assertEqual(c.get("/api/me").json()["role"],"owner")

    def test_logout_revokes_server_session(self):
        with self.client(NORTH) as c:
            token=c.cookies.get(COOKIE_NAME)
            self.assertEqual(c.post("/api/auth/logout").status_code,200)
            self.assertEqual(c.get("/api/me").status_code,401)
            r=c.get("/api/me",headers={"Cookie":f"{COOKIE_NAME}={token}"})
            self.assertEqual(r.status_code,401)

    def test_expired_and_tampered_sessions_denied(self):
        with self.client(NORTH) as c:
            with transaction(self.path,write=True) as con:
                con.execute("UPDATE sessions SET expires_at=?",(int(time.time())-1,))
            self.assertEqual(c.get("/api/dashboard").status_code,401)
            self.assertEqual(c.get("/api/me",headers={"Cookie":f"{COOKIE_NAME}=invalid-token"}).status_code,401)

    def test_employee_cannot_access_owner_endpoints_or_elevate_role(self):
        with self.client(EMP) as c:
            self.assertEqual(c.get("/api/inventory").status_code,200)
            data=c.get("/api/inventory").json()
            self.assertEqual(set(data),{"products"})
            self.assertNotIn("cost",data["products"][0])
            self.assertEqual(c.get("/api/dashboard?role=owner",headers={"X-Role":"owner"}).status_code,403)
            self.assertEqual(c.post("/api/demo/sales",json=SALE).status_code,403)
            self.assertEqual(c.post("/api/demo/sales/DEMO-1-1021/return",json={"operation_key":"employee-return"}).status_code,403)
            self.assertEqual(c.get("/api/me").json()["role"],"employee")

    def test_owner_reports_are_tenant_scoped_including_shared_local_ids(self):
        with self.client(NORTH) as a,self.client(HARBOR) as b:
            left=a.get("/api/dashboard").json()
            right=b.get("/api/dashboard?business_id=1").json()
            self.assertEqual(left["stock"],562)
            self.assertEqual(right["stock"],30)
            self.assertEqual(right["summary"]["netSales"],8400)
            self.assertEqual(right["summary"]["grossProfit"],4800)
            self.assertEqual({p["id"] for p in right["products"]},{"P01","H02"})
            self.assertEqual({c["name"] for c in right["customers"]},{"Harbor Customer A","Harbor Customer B"})
            self.assertEqual(right["orders"][0]["customer"],"Harbor Customer A")
            self.assertNotIn("Harbor",str(left))
            self.assertNotIn("Essential Crew Tee",str(right))
            self.assertEqual(sum(s["current"] for s in right["series"]),8400)
            self.assertEqual(sum(w["netSales"] for w in right["winners"]),8400)
            self.assertEqual(sum(c["spend"] for c in right["customers"]),8400)

    def test_cross_tenant_writes_rejected_or_scoped(self):
        with self.client(NORTH) as a,self.client(HARBOR) as b:
            initial=b.get("/api/dashboard").json()
            sale=a.post("/api/demo/sales",json=SALE)
            self.assertEqual(sale.status_code,200)
            self.assertEqual(b.get("/api/dashboard").json(),initial)
            order_id=sale.json()["orderId"]
            self.assertEqual(b.post(f"/api/demo/sales/{order_id}/return",json={"operation_key":"cross-return-001"}).status_code,404)
            self.assertEqual(b.post("/api/demo/sales",json={**SALE,"product_id":"P03"}).status_code,404)
            self.assertEqual(b.post("/api/demo/sales",json={**SALE,"business_id":1}).status_code,422)
            # Reuse same local product ID and operation key across tenants; legitimate separate operations.
            own=b.post("/api/demo/sales",json=SALE)
            self.assertEqual(own.status_code,200)
            self.assertNotEqual(own.json()["orderId"],order_id)
            self.assertEqual(own.json()["total"],8400)
            self.assertEqual(b.get("/api/dashboard").json()["stock"],28)
            self.assertEqual(a.get("/api/dashboard").json()["stock"],560)

    def test_employee_tenant_scope(self):
        with self.client(HARBOR_EMP) as c:
            products=c.get("/api/inventory?business_id=1").json()["products"]
            self.assertEqual({p["name"] for p in products},{"Harbor Canvas Tote","Harbor Ceramic Mug"})
            self.assertEqual(c.get("/api/dashboard").status_code,403)

    def test_origin_check_all_mutations(self):
        with self.client(NORTH) as c:
            self.assertEqual(c.post("/api/demo/sales",json=SALE,headers={"Origin":"https://untrusted.example"}).status_code,403)
            self.assertEqual(c.post("/api/auth/logout",headers={"Origin":"https://untrusted.example"}).status_code,403)
            self.assertEqual(c.get("/api/me").status_code,200)
        with TestClient(create_app(self.path)) as c:
            self.assertEqual(c.post("/api/auth/login",json=NORTH).status_code,403)

    def test_session_rotation_and_stale_tab_context(self):
        with self.client(NORTH) as c:
            old=c.cookies.get(COOKIE_NAME)
            self.assertEqual(c.post("/api/auth/login",json=HARBOR).status_code,200)
            self.assertEqual(c.get("/api/me",headers={"Cookie":f"{COOKIE_NAME}={old}"}).status_code,401)
            self.assertEqual(c.get("/api/dashboard",headers={"X-BizPilot-Context":"1:1"}).status_code,401)
            self.assertEqual(c.post("/api/demo/sales",json=SALE,headers={"X-BizPilot-Context":"1:1"}).status_code,401)
            self.assertEqual(c.get("/api/dashboard").json()["stock"],30)

    def test_membership_revocation_applies_to_existing_session(self):
        with self.client(NORTH) as c:
            with transaction(self.path,write=True) as con:
                con.execute("UPDATE memberships SET active=0 WHERE user_id=1")
            self.assertEqual(c.get("/api/dashboard").status_code,401)

    def test_composite_fk_rejects_cross_tenant_product(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with transaction(self.path,write=True) as con:
                con.execute("INSERT INTO orders(business_id,seq,id,day,customer_id,product_id,quantity,unit_price,unit_cost,discount,status) VALUES (2,99,'bad',0,1,'P03',1,100,50,0,'Completed')")

    def test_separate_day7_database_rejects_day6_schema(self):
        legacy=Path(self.tmpcase.name)/"old.sqlite3"
        with closing(sqlite3.connect(legacy)) as con, con:
            con.execute("CREATE TABLE products(id TEXT PRIMARY KEY)")
            con.execute("INSERT INTO products VALUES ('old')")
        with self.assertRaises(RuntimeError):
            initialize(legacy)
        with closing(sqlite3.connect(legacy)) as con, con:
            self.assertEqual(con.execute("SELECT id FROM products").fetchone()[0],"old")

if __name__=="__main__":
    unittest.main()

