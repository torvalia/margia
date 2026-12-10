"""Validate all critical queries against real TORVALIA DB before deploy."""
import psycopg2

conn = psycopg2.connect('postgresql://kolossus_ro:kro_gTkBuqeddsbnEk0FCyh5taEIqKzf@ep-mute-glade-bcgb3au9.c-16.us-east-1.aws.neon.tech/torvalia?sslmode=require')
cur = conn.cursor()

tests = [
    ("MARGINS - vendor summary", """
        SELECT e.full_name as entidad,
            ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_pct,
            ROUND(SUM(sol.unit_price*sol.qty),2) as venta_total_mxn,
            COUNT(*) as num_lineas
        FROM torvalia.sales_order_lines sol
        JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
        JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id
        GROUP BY e.full_name ORDER BY venta_total_mxn DESC LIMIT 5
    """),
    ("MARGINS - customer summary", """
        SELECT c.name as entidad,
            ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_pct,
            ROUND(SUM(sol.unit_price*sol.qty),2) as venta_total_mxn
        FROM torvalia.sales_order_lines sol
        JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
        JOIN torvalia.customers c ON c.customer_id = so.customer_id
        GROUP BY c.name ORDER BY venta_total_mxn DESC LIMIT 3
    """),
    ("MARGINS - category summary", """
        SELECT p.category as entidad,
            ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_pct,
            ROUND(SUM(sol.unit_price*sol.qty),2) as venta_total_mxn
        FROM torvalia.sales_order_lines sol
        JOIN torvalia.products p ON p.product_id = sol.product_id
        JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
        GROUP BY p.category ORDER BY venta_total_mxn DESC
    """),
    ("MARGINS - branch summary", """
        SELECT w.name as entidad,
            ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_pct,
            ROUND(SUM(sol.unit_price*sol.qty),2) as venta_total_mxn
        FROM torvalia.sales_order_lines sol
        JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
        JOIN torvalia.warehouses w ON w.warehouse_id = so.warehouse_id
        GROUP BY w.name ORDER BY venta_total_mxn DESC
    """),
    ("ALERTS - cost increases", """
        SELECT p.name, p.standard_cost, pch.unit_cost, pch.effective_date,
            ROUND((pch.unit_cost - p.standard_cost)/NULLIF(p.standard_cost,0)*100,2) as pct
        FROM torvalia.product_cost_history pch
        JOIN torvalia.products p ON p.product_id = pch.product_id
        WHERE pch.unit_cost > p.standard_cost * 1.03
        LIMIT 3
    """),
    ("ALERTS - unapproved discounts", """
        SELECT e.full_name, COUNT(*), ROUND(AVG(sol.discount_pct)*100,2) as desc_pct
        FROM torvalia.sales_order_lines sol
        JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
        JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id
        LEFT JOIN torvalia.discount_approvals da ON da.order_id = sol.order_id
        WHERE sol.discount_pct > 0.15 AND da.approval_id IS NULL
        GROUP BY e.full_name HAVING COUNT(*) > 2
        ORDER BY 2 DESC LIMIT 3
    """),
    ("DISCOUNTS - unapproved", """
        SELECT sol.line_id, so.order_number, e.full_name, p.name, sol.discount_pct,
            ROUND(sol.list_price*sol.qty*sol.discount_pct,2) as impacto
        FROM torvalia.sales_order_lines sol
        JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
        JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id
        JOIN torvalia.products p ON p.product_id = sol.product_id
        LEFT JOIN torvalia.discount_approvals da ON da.order_id = sol.order_id
        WHERE sol.discount_pct > 0.05 AND da.approval_id IS NULL
        ORDER BY impacto DESC LIMIT 3
    """),
    ("COSTS - increases", """
        SELECT p.name, p.standard_cost, pch.unit_cost, pch.effective_date,
            CURRENT_DATE - pch.effective_date::date as days
        FROM torvalia.product_cost_history pch
        JOIN torvalia.products p ON p.product_id = pch.product_id
        LEFT JOIN torvalia.suppliers s ON s.supplier_id = p.supplier_id
        WHERE pch.unit_cost > p.standard_cost * 1.03
        LIMIT 3
    """),
    ("META - freshness", """
        SELECT MAX(order_date) FROM torvalia.sales_orders
    """),
    ("SIMULATOR - vendor options", """
        SELECT DISTINCT full_name FROM torvalia.employees
        WHERE role ILIKE '%vend%' OR department ILIKE '%venta%' OR department ILIKE '%comercial%'
        ORDER BY full_name LIMIT 5
    """),
    ("SIMULATOR - baseline", """
        SELECT ROUND(SUM(sol.unit_price*sol.qty),2) as revenue,
            ROUND(SUM(sol.unit_cost*sol.qty),2) as cost,
            ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margin_pct
        FROM torvalia.sales_order_lines sol
        JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
        JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id
        WHERE e.full_name::text = 'Ricardo Ibarra Solís'
    """),
    ("CHAT - menor margen", """
        SELECT e.full_name as vendedor,
            ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_pct
        FROM torvalia.sales_order_lines sol
        JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
        JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id
        GROUP BY e.full_name ORDER BY margen_pct ASC LIMIT 5
    """),
]

passed = 0
failed = 0
for name, sql in tests:
    try:
        cur.execute(sql)
        rows = cur.fetchall()
        print(f"  PASS [{name}] — {len(rows)} rows, first: {rows[0] if rows else 'empty'}")
        passed += 1
    except Exception as e:
        print(f"  FAIL [{name}] — {e}")
        failed += 1

conn.close()
print(f"\n{'='*50}")
print(f"RESULTS: {passed} passed, {failed} failed")
if failed == 0:
    print("ALL QUERIES VALID — safe to deploy")
else:
    print("FIX FAILURES BEFORE DEPLOYING")
