"""Demo data for TORVALIA - all fictional for demonstration purposes."""
import pandas as pd
from datetime import date, timedelta
import random

# ── Sellers ──────────────────────────────────────────────────────────────────
SELLERS = [
    {"id": "V01", "nombre": "Carlos Reyes", "sucursal": "CDMX Norte", "meta_mensual": 850000},
    {"id": "V02", "nombre": "Sofía Martínez", "sucursal": "Monterrey", "meta_mensual": 920000},
    {"id": "V03", "nombre": "Luis Herrera", "sucursal": "Guadalajara", "meta_mensual": 780000},
    {"id": "V04", "nombre": "Ana Torres", "sucursal": "CDMX Sur", "meta_mensual": 680000},
    {"id": "V05", "nombre": "Jorge Méndez", "sucursal": "Puebla", "meta_mensual": 600000},
]

# ── Clients ───────────────────────────────────────────────────────────────────
CLIENTS = [
    {"id": "C001", "nombre": "Constructora Del Valle S.A.", "segmento": "A", "vendedor_id": "V01"},
    {"id": "C002", "nombre": "Metalúrgica Regiomontana", "segmento": "A", "vendedor_id": "V02"},
    {"id": "C003", "nombre": "Ferretería El Martillo", "segmento": "B", "vendedor_id": "V01"},
    {"id": "C004", "nombre": "Industrias Tapatías S.A.", "segmento": "A", "vendedor_id": "V03"},
    {"id": "C005", "nombre": "Suministros Azteca", "segmento": "B", "vendedor_id": "V04"},
    {"id": "C006", "nombre": "Grupo Industrial Poblano", "segmento": "B", "vendedor_id": "V05"},
    {"id": "C007", "nombre": "Tecnometales del Norte", "segmento": "A", "vendedor_id": "V02"},
    {"id": "C008", "nombre": "Distribuidora Central MX", "segmento": "C", "vendedor_id": "V04"},
]

# ── Products / Catalog ────────────────────────────────────────────────────────
PRODUCTS = [
    {"id": "P001", "descripcion": "Válvula de bola 1/2\" acero inox", "categoria": "Válvulas", "proveedor": "VALTEC S.A.", "costo_actual": 285.0, "precio_lista": 480.0},
    {"id": "P002", "descripcion": "Tuerca hexagonal M12 zinc", "categoria": "Tornillería", "proveedor": "FERROMEX", "costo_actual": 4.50, "precio_lista": 9.00},
    {"id": "P003", "descripcion": "Manguera hidráulica 3/4\" 100bar", "categoria": "Mangueras", "proveedor": "HYDRATECH", "costo_actual": 320.0, "precio_lista": 560.0},
    {"id": "P004", "descripcion": "Rodamiento 6205 2RS", "categoria": "Rodamientos", "proveedor": "SKF México", "costo_actual": 95.0, "precio_lista": 180.0},
    {"id": "P005", "descripcion": "Aceite hidráulico ISO 46 tambor", "categoria": "Lubricantes", "proveedor": "PEMEX Lubricantes", "costo_actual": 1850.0, "precio_lista": 2900.0},
    {"id": "P006", "descripcion": "Sellador Loctite 243 50ml", "categoria": "Adhesivos", "proveedor": "Henkel México", "costo_actual": 125.0, "precio_lista": 220.0},
    {"id": "P007", "descripcion": "Compresor pistón 2HP 24L", "categoria": "Equipo", "proveedor": "TRUPER", "costo_actual": 3200.0, "precio_lista": 5500.0},
    {"id": "P008", "descripcion": "Cable eléctrico 10AWG THHN", "categoria": "Eléctrico", "proveedor": "CONDUMEX", "costo_actual": 18.50, "precio_lista": 32.0},
    {"id": "P009", "descripcion": "Filtro de aire 1\" NPT", "categoria": "Neumática", "proveedor": "PARKER", "costo_actual": 420.0, "precio_lista": 720.0},
    {"id": "P010", "descripcion": "Llave de paso 3/4\" bronce", "categoria": "Válvulas", "proveedor": "VALTEC S.A.", "costo_actual": 145.0, "precio_lista": 260.0},
]

# ── Discount Policy (Política de Descuentos) ──────────────────────────────────
DISCOUNT_POLICY = {
    "fuente": "Política de Descuentos y Márgenes TORVALIA v2.3 — Oct 2024",
    "reglas": [
        {"segmento": "A", "max_sin_aprobacion": 0.10, "max_con_gerente": 0.18, "max_con_finanzas": 0.25},
        {"segmento": "B", "max_sin_aprobacion": 0.07, "max_con_gerente": 0.14, "max_con_finanzas": 0.20},
        {"segmento": "C", "max_sin_aprobacion": 0.05, "max_con_gerente": 0.10, "max_con_finanzas": 0.15},
    ],
    "margen_minimo": 0.18,
    "margen_alerta": 0.22,
    "nota": "Todo descuento que lleve el margen bruto por debajo del 18% requiere aprobación de Finanzas.",
}

# ── Orders (last 90 days) ─────────────────────────────────────────────────────
random.seed(42)
_base_date = date(2026, 12, 1)

def _gen_orders():
    orders = []
    order_id = 1001
    for day_offset in range(90, 0, -1):
        order_date = _base_date - timedelta(days=day_offset)
        num_orders = random.randint(2, 6)
        for _ in range(num_orders):
            client = random.choice(CLIENTS)
            product = random.choice(PRODUCTS)
            qty = random.randint(1, 50)
            # Some orders have aggressive discounts
            discount_pct = random.choices(
                [0.0, 0.05, 0.08, 0.10, 0.12, 0.15, 0.20, 0.25],
                weights=[20, 25, 20, 15, 8, 5, 4, 3], k=1
            )[0]
            precio_lista = product["precio_lista"]
            precio_venta = round(precio_lista * (1 - discount_pct), 2)
            costo = product["costo_actual"]
            margen = round((precio_venta - costo) / precio_venta, 4) if precio_venta > 0 else 0
            # Approval status
            segmento = client["segmento"]
            policy_row = next(r for r in DISCOUNT_POLICY["reglas"] if r["segmento"] == segmento)
            if discount_pct <= policy_row["max_sin_aprobacion"]:
                aprobacion = "Automática"
            elif discount_pct <= policy_row["max_con_gerente"]:
                aprobacion = random.choice(["Gerente Comercial", "Sin aprobación registrada"])
            elif discount_pct <= policy_row["max_con_finanzas"]:
                aprobacion = random.choice(["Finanzas", "Sin aprobación registrada"])
            else:
                aprobacion = "Sin aprobación registrada"

            orders.append({
                "pedido_id": f"PED-{order_id}",
                "fecha": order_date.isoformat(),
                "cliente_id": client["id"],
                "cliente_nombre": client["nombre"],
                "segmento_cliente": segmento,
                "vendedor_id": client["vendedor_id"],
                "producto_id": product["id"],
                "producto_descripcion": product["descripcion"],
                "categoria": product["categoria"],
                "cantidad": qty,
                "precio_lista": precio_lista,
                "descuento_pct": discount_pct,
                "precio_venta": precio_venta,
                "costo_unitario": costo,
                "monto_venta": round(precio_venta * qty, 2),
                "monto_costo": round(costo * qty, 2),
                "margen_pct": margen,
                "margen_mxn": round((precio_venta - costo) * qty, 2),
                "aprobacion_descuento": aprobacion,
            })
            order_id += 1
    return orders

ORDERS_RAW = _gen_orders()


def get_orders_df():
    return pd.DataFrame(ORDERS_RAW)


def get_sellers_df():
    return pd.DataFrame(SELLERS)


def get_clients_df():
    return pd.DataFrame(CLIENTS)


def get_products_df():
    return pd.DataFrame(PRODUCTS)


# ── Cost increases (last 60 days) ─────────────────────────────────────────────
COST_INCREASES = [
    {"id": "CI-001", "fecha": "2026-11-01", "producto_id": "P001", "producto_desc": "Válvula de bola 1/2\" acero inox",
     "proveedor": "VALTEC S.A.", "costo_anterior": 240.0, "costo_nuevo": 285.0, "variacion_pct": 0.1875,
     "impacto_estimado_mxn": 42750, "estado": "Pendiente de acción", "causa": "Alza en acero inox (+22% LME Oct-2026)"},
    {"id": "CI-002", "fecha": "2026-11-08", "producto_id": "P003", "producto_desc": "Manguera hidráulica 3/4\" 100bar",
     "proveedor": "HYDRATECH", "costo_anterior": 290.0, "costo_nuevo": 320.0, "variacion_pct": 0.1034,
     "impacto_estimado_mxn": 18600, "estado": "Propuesta de ajuste generada", "causa": "Incremento caucho sintético"},
    {"id": "CI-003", "fecha": "2026-11-15", "producto_id": "P005", "producto_desc": "Aceite hidráulico ISO 46 tambor",
     "proveedor": "PEMEX Lubricantes", "costo_anterior": 1750.0, "costo_nuevo": 1850.0, "variacion_pct": 0.0571,
     "impacto_estimado_mxn": 35000, "estado": "Pendiente de acción", "causa": "Ajuste precio referencia PEMEX Q4-2026"},
    {"id": "CI-004", "fecha": "2026-11-22", "producto_id": "P004", "producto_desc": "Rodamiento 6205 2RS",
     "proveedor": "SKF México", "costo_anterior": 88.0, "costo_nuevo": 95.0, "variacion_pct": 0.0795,
     "impacto_estimado_mxn": 12250, "estado": "Revisado - sin acción", "causa": "Tipo de cambio USD/MXN"},
    {"id": "CI-005", "fecha": "2026-11-28", "producto_id": "P009", "producto_desc": "Filtro de aire 1\" NPT",
     "proveedor": "PARKER", "costo_anterior": 395.0, "costo_nuevo": 420.0, "variacion_pct": 0.0633,
     "impacto_estimado_mxn": 9500, "estado": "Pendiente de acción", "causa": "Lista de precios PARKER 2026-Q4"},
]


def get_cost_increases_df():
    return pd.DataFrame(COST_INCREASES)


# ── Drafts ────────────────────────────────────────────────────────────────────
DRAFTS = [
    {"id": "BOR-001", "tipo": "Ajuste de precio", "fecha_creacion": "2026-11-10", "creado_por": "Ana Torres",
     "producto_id": "P003", "descripcion": "Propuesta ajuste precio manguera hidráulica por alza HYDRATECH",
     "estado": "Pendiente aprobación Gerente", "impacto_estimado_mxn": 18600},
    {"id": "BOR-002", "tipo": "Aviso de descuento", "fecha_creacion": "2026-11-18", "creado_por": "Carlos Reyes",
     "cliente_id": "C001", "descripcion": "Solicitud descuento 20% Constructora Del Valle para contrato anual",
     "estado": "Aprobado por Finanzas", "impacto_estimado_mxn": -45000},
    {"id": "BOR-003", "tipo": "Reporte de alerta", "fecha_creacion": "2026-11-25", "creado_por": "Sistema",
     "descripcion": "Alerta: margen promedio CDMX Sur cayó a 16.4% en noviembre", "estado": "Pendiente revisión Analista",
     "impacto_estimado_mxn": -28000},
    {"id": "BOR-004", "tipo": "Ajuste de precio", "fecha_creacion": "2026-11-29", "creado_por": "Sofía Martínez",
     "producto_id": "P001", "descripcion": "Propuesta ajuste precio válvulas por alza acero inox",
     "estado": "Borrador", "impacto_estimado_mxn": 42750},
]


def get_drafts_df():
    return pd.DataFrame(DRAFTS)


# ── KPI summary ───────────────────────────────────────────────────────────────
def get_kpi_summary(orders_df=None):
    if orders_df is None:
        orders_df = get_orders_df()
    total_venta = orders_df["monto_venta"].sum()
    total_costo = orders_df["monto_costo"].sum()
    margen_mxn = total_venta - total_costo
    margen_pct = margen_mxn / total_venta if total_venta > 0 else 0
    pedidos_bajo_margen = orders_df[orders_df["margen_pct"] < DISCOUNT_POLICY["margen_minimo"]]
    sin_aprobacion = orders_df[orders_df["aprobacion_descuento"] == "Sin aprobación registrada"]
    return {
        "total_venta_mxn": total_venta,
        "total_costo_mxn": total_costo,
        "margen_bruto_mxn": margen_mxn,
        "margen_bruto_pct": margen_pct,
        "num_pedidos": len(orders_df),
        "pedidos_bajo_margen": len(pedidos_bajo_margen),
        "impacto_bajo_margen_mxn": pedidos_bajo_margen["margen_mxn"].sum(),
        "descuentos_sin_aprobacion": len(sin_aprobacion),
        "impacto_sin_aprobacion_mxn": sin_aprobacion["monto_venta"].sum(),
    }
