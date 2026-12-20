from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from fastapi.testclient import TestClient
from app.main import create_app
from app.database import transaction, record_sale, initialize
from shutil import copyfile
ORIGIN={"Origin":"http://127.0.0.1:5173"}
OWNER={"email":"owner@northline.example","password":"NorthlineDemo7!"}

class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.template_dir=TemporaryDirectory()
        cls.template=Path(cls.template_dir.name)/"template.sqlite3"
        initialize(cls.template)

    @classmethod
    def tearDownClass(cls):
        cls.template_dir.cleanup()

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name)/"test.sqlite3"
        copyfile(self.template,self.path)
        self.client = TestClient(create_app(self.path),headers=ORIGIN)
        self.client.__enter__()
        self.assertEqual(self.client.post("/api/auth/login",json=OWNER).status_code,200)

    def tearDown(self):
        self.client.__exit__(None,None,None)
        self.temp.cleanup()

    def dashboard(self, days=30):
        response = self.client.get(f"/api/dashboard?days={days}")
        self.assertEqual(response.status_code,200,response.text)
        return response.json()

    def sale(self, key="test-sale-001", quantity=5, product="P01", customer=1, **extra):
        return self.client.post("/api/demo/sales",json={
            "operation_key":key,"product_id":product,"customer_id":customer,"quantity":quantity,**extra})

    def returned(self, order_id, key="test-return-001"):
        return self.client.post(f"/api/demo/sales/{order_id}/return",json={"operation_key":key})

    def stock(self, product="P01"):
        return next(p["available"] for p in self.dashboard()["products"] if p["id"]==product)

    def test_baseline_matches_day5(self):
        d=self.dashboard()
        self.assertEqual(d["stock"],562)
        self.assertEqual(d["summary"]["completed"],194)
        self.assertEqual(d["summary"]["returned"],9)
        self.assertEqual(round(d["summary"]["netSales"]/100),23995)
        self.assertEqual(round(d["summary"]["grossProfit"]/100),13205)
        self.assertNotIn("cost", d["products"][0])
        self.assertNotIn("unitCost", d["orders"][0])

    def test_chart_totals_and_customer_reports_match_revenue(self):
        for days in (7,30,90):
            d=self.dashboard(days)
            self.assertEqual(sum(s["current"] for s in d["series"]),d["summary"]["netSales"])
            self.assertEqual(sum(s["previous"] for s in d["series"]),d["prior"]["netSales"])
            self.assertEqual(sum(s["spend"] for s in d["customers"]),d["summary"]["netSales"])
            self.assertEqual(sum(s["netSales"] for s in d["winners"]),d["summary"]["netSales"])

    def test_record_sale_updates_inventory_and_revenue(self):
        before=self.dashboard()
        r=self.sale()
        self.assertEqual(r.status_code,200,r.text)
        after=self.dashboard()
        self.assertEqual(self.stock(),181)
        self.assertEqual(after["summary"]["netSales"]-before["summary"]["netSales"],16000)
        self.assertEqual(after["summary"]["grossProfit"]-before["summary"]["grossProfit"],9500)
        self.assertEqual(after["summary"]["completed"],before["summary"]["completed"]+1)
        self.assertEqual(after["orders"][0]["id"],r.json()["orderId"])

    def test_sale_replay_and_payload_conflict(self):
        first=self.sale()
        second=self.sale()
        self.assertEqual(first.json(),second.json())
        self.assertEqual(self.stock(),181)
        changed=self.sale(quantity=3)
        self.assertEqual(changed.status_code,409)
        self.assertEqual(self.stock(),181)

    def test_full_return_and_duplicate_prevention(self):
        before=self.dashboard()
        order_id=self.sale().json()["orderId"]
        r=self.returned(order_id)
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.returned(order_id).json(),r.json())
        self.assertEqual(self.returned(order_id,"other-return-002").status_code,409)
        self.assertEqual(self.stock(),186)
        after=self.dashboard()
        self.assertEqual(before["summary"]["netSales"],after["summary"]["netSales"])
        self.assertEqual(before["summary"]["grossProfit"],after["summary"]["grossProfit"])
        self.assertEqual(after["summary"]["returned"],before["summary"]["returned"]+1)

    def test_out_of_stock_rejected_without_mutation(self):
        before=self.dashboard()
        self.assertEqual(self.sale(product="P06").status_code,409)
        self.assertEqual(self.sale(quantity=187).status_code,409)
        self.assertEqual(before,self.dashboard())

    def test_validation_unknown_ids_and_untrusted_price(self):
        self.assertEqual(self.sale(quantity=0).status_code,422)
        self.assertEqual(self.sale(quantity=-1).status_code,422)
        self.assertEqual(self.sale(quantity=2.5).status_code,422)
        self.assertEqual(self.sale(product="missing").status_code,404)
        self.assertEqual(self.sale(customer=99999).status_code,404)
        self.assertEqual(self.sale(unit_price=1).status_code,422)
        self.assertEqual(self.client.get("/api/dashboard?days=10").status_code,422)

    def test_persistence_across_app_restart(self):
        result=self.sale().json()
        with TestClient(create_app(self.path),headers=ORIGIN) as new_client:
            self.assertEqual(new_client.post("/api/auth/login",json=OWNER).status_code,200)
            d=new_client.get("/api/dashboard").json()
            self.assertEqual(d["stock"],557)
            self.assertEqual(d["orders"][0]["id"],result["orderId"])

    def test_competing_sales_only_one_can_take_last_units(self):
        def attempt(n):
            return self.sale(key=f"parallel-sale-{n}",quantity=9,product="P03").status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(attempt,[1,2]))
        self.assertEqual(sorted(results),[200,409])
        self.assertEqual(self.stock("P03"),0)

    def test_rollback_if_movement_insert_fails(self):
        with transaction(self.path,write=True) as con:
            con.execute("""CREATE TRIGGER reject_movement BEFORE INSERT ON stock_movements
                WHEN NEW.reason='demo sale' BEGIN SELECT RAISE(ABORT,'test failure'); END""")
        import sqlite3
        with self.assertRaises(sqlite3.IntegrityError):
            record_sale(self.path,1,"rollback-001","P01",1,5)
        self.assertEqual(self.stock(),186)
        with transaction(self.path) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM operations").fetchone()[0],0)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM orders WHERE is_demo_operation=1").fetchone()[0],0)

    def test_seed_orders_cannot_be_returned(self):
        order_id=self.dashboard()["orders"][0]["id"]
        self.assertEqual(self.returned(order_id).status_code,409)

    def test_stock_movements_reconcile_current_balance(self):
        result=self.sale().json()
        self.returned(result["orderId"])
        with transaction(self.path) as con:
            rows=con.execute("""SELECT p.id,p.available,SUM(m.delta) movement_total FROM products p
                JOIN stock_movements m ON p.business_id=m.business_id AND p.id=m.product_id WHERE p.business_id=1 GROUP BY p.id""").fetchall()
        self.assertEqual(len(rows),8)
        self.assertTrue(all(r["available"]==r["movement_total"] for r in rows))

if __name__=="__main__":
    unittest.main()
