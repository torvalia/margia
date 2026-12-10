import psycopg2

conn = psycopg2.connect('postgresql://kolossus_ro:kro_gTkBuqeddsbnEk0FCyh5taEIqKzf@ep-mute-glade-bcgb3au9.c-16.us-east-1.aws.neon.tech/torvalia?sslmode=require')
cur = conn.cursor()

# All schemas
cur.execute("SELECT schema_name FROM information_schema.schemata ORDER BY schema_name")
schemas = [r[0] for r in cur.fetchall()]
print('SCHEMAS:', schemas)

# All tables across all non-system schemas
cur.execute("""
    SELECT table_schema, table_name
    FROM information_schema.tables
    WHERE table_schema NOT IN ('pg_catalog','information_schema','pg_toast')
      AND table_type='BASE TABLE'
    ORDER BY table_schema, table_name
""")
tables = cur.fetchall()
print(f'\nTOTAL TABLES: {len(tables)}')
for schema, table in tables:
    cur.execute(f'SELECT COUNT(*) FROM "{schema}"."{table}"')
    count = cur.fetchone()[0]
    cur.execute(f"""
        SELECT column_name, data_type
        FROM information_schema.columns
        WHERE table_schema='{schema}' AND table_name='{table}'
        ORDER BY ordinal_position
    """)
    cols = [(r[0], r[1]) for r in cur.fetchall()]
    print(f'\n  {schema}.{table}: {count} rows')
    print(f'  COLS: {[c[0] for c in cols]}')

conn.close()
