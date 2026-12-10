import psycopg2

conn = psycopg2.connect('postgresql://kolossus_ro:kro_gTkBuqeddsbnEk0FCyh5taEIqKzf@ep-mute-glade-bcgb3au9.c-16.us-east-1.aws.neon.tech/torvalia?sslmode=require')
cur = conn.cursor()

key_tables = [
    'sales_order_lines', 'sales_orders', 'products', 'employees',
    'customers', 'warehouses', 'product_cost_history', 'discount_approvals',
    'suppliers', 'invoices', 'purchase_orders', 'purchase_order_lines',
]

for t in key_tables:
    cur.execute(f"SELECT column_name FROM information_schema.columns WHERE table_schema='torvalia' AND table_name='{t}' ORDER BY ordinal_position")
    cols = [r[0] for r in cur.fetchall()]
    print(f'{t}: {cols}')

# Test a real margin query
print('\n--- TEST MARGIN QUERY ---')
cur.execute("""
    SELECT
        e.full_name as vendedor,
        ROUND(SUM(sol.unit_price * sol.qty - sol.unit_cost * sol.qty) / NULLIF(SUM(sol.unit_price * sol.qty), 0) * 100, 2) as margen_pct,
        SUM(sol.unit_price * sol.qty) as venta_total
    FROM torvalia.sales_order_lines sol
    JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
    JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id
    GROUP BY e.full_name
    ORDER BY margen_pct ASC
    LIMIT 5
""")
rows = cur.fetchall()
print('Vendedores con menor margen:')
for r in rows:
    print(f'  {r[0]}: {r[1]}% | venta: {r[2]}')

conn.close()
print('\nDone.')
