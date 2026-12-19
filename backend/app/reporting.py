"""Deterministic reports calculated on the server from one database snapshot."""
from datetime import date, timedelta
from .database import AS_OF, transaction

def totals(con, start, end):
    row = con.execute("""SELECT
        COALESCE(SUM(CASE WHEN status='Completed' THEN quantity*unit_price-discount ELSE 0 END),0) netSales,
        COALESCE(SUM(CASE WHEN status='Completed' THEN quantity*(unit_price-unit_cost)-discount ELSE 0 END),0) grossProfit,
        COUNT(CASE WHEN status='Completed' THEN 1 END) completed,
        COUNT(CASE WHEN status='Returned' THEN 1 END) returned
        FROM orders WHERE day>=? AND day<?""", (start, end)).fetchone()
    return dict(row)

def dashboard(path, days):
    with transaction(path) as con:
        products = [dict(r) for r in con.execute("SELECT id,name,category,sku,price,available,threshold,tone FROM products ORDER BY id")]
        customers = [dict(r) for r in con.execute("""SELECT c.id,c.name,
            COUNT(o.id) orders, COALESCE(SUM(o.quantity*o.unit_price-o.discount),0) spend
            FROM customers c LEFT JOIN orders o ON o.customer_id=c.id AND o.day<? AND o.status='Completed'
            GROUP BY c.id ORDER BY spend DESC,c.id""", (days,))]
        orders = [dict(r) for r in con.execute("""SELECT o.id,o.day,c.name customer,
            o.product_id productId,o.quantity,o.quantity*o.unit_price-o.discount total,o.status,
            CASE WHEN o.is_demo_operation=1 AND o.status='Completed' THEN 1 ELSE 0 END returnable
            FROM orders o JOIN customers c ON c.id=o.customer_id WHERE o.day<? ORDER BY day,seq DESC""",(days,))]
        for order in orders:
            order["returnable"] = bool(order["returnable"])
        winners = [dict(r) for r in con.execute("""SELECT p.id,p.name,
            COALESCE(SUM(o.quantity),0) units,
            COALESCE(SUM(o.quantity*o.unit_price-o.discount),0) netSales
            FROM products p LEFT JOIN orders o ON o.product_id=p.id AND o.day<? AND o.status='Completed'
            GROUP BY p.id ORDER BY units DESC,p.id""",(days,))]
        bins = {7:7,30:6,90:9}[days]
        series=[]
        for i in range(bins):
            start, end = i*days//bins, (i+1)*days//bins
            offset = days-end
            label = date.fromisoformat(AS_OF)-timedelta(days=days-start-1)
            series.append({"label":f"{label.strftime('%b')} {label.day}",
                           "current":totals(con,offset,offset+end-start)["netSales"],
                           "previous":totals(con,offset+days,offset+days+end-start)["netSales"]})
        return {"asOf":AS_OF,"currency":"USD","days":days,"summary":totals(con,0,days),
                "prior":totals(con,days,2*days),"products":products,"customers":customers,
                "orders":orders,"winners":winners,"series":series,"stock":sum(p["available"] for p in products)}
