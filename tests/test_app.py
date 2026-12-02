"""Tests for Margia app core functionality."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_demo_data_imports():
    from data.demo_data import (get_orders_df, get_sellers_df, get_clients_df,
                                 get_products_df, get_cost_increases_df, get_drafts_df,
                                 get_kpi_summary, DISCOUNT_POLICY, SELLERS, CLIENTS, PRODUCTS)
    assert len(SELLERS) > 0
    assert len(CLIENTS) > 0
    assert len(PRODUCTS) > 0


def test_orders_df():
    from data.demo_data import get_orders_df
    df = get_orders_df()
    assert len(df) > 0
    required_cols = ["pedido_id", "fecha", "cliente_nombre", "vendedor_id",
                     "monto_venta", "monto_costo", "margen_pct", "descuento_pct",
                     "aprobacion_descuento"]
    for col in required_cols:
        assert col in df.columns, f"Missing column: {col}"


def test_margen_calculation():
    from data.demo_data import get_orders_df
    df = get_orders_df()
    # Margen should be (precio_venta - costo) / precio_venta
    sample = df[df["precio_venta"] > 0].head(100)
    computed = ((sample["precio_venta"] - sample["costo_unitario"]) / sample["precio_venta"]).round(4)
    assert ((computed - sample["margen_pct"]).abs() < 0.01).all(), "Margen calculation inconsistency"


def test_kpi_summary():
    from data.demo_data import get_kpi_summary
    kpi = get_kpi_summary()
    assert kpi["total_venta_mxn"] > 0
    assert 0 < kpi["margen_bruto_pct"] < 1
    assert kpi["num_pedidos"] > 0
    assert "pedidos_bajo_margen" in kpi
    assert "descuentos_sin_aprobacion" in kpi


def test_discount_policy():
    from data.demo_data import DISCOUNT_POLICY
    assert "reglas" in DISCOUNT_POLICY
    assert "margen_minimo" in DISCOUNT_POLICY
    assert len(DISCOUNT_POLICY["reglas"]) == 3
    for rule in DISCOUNT_POLICY["reglas"]:
        assert rule["max_sin_aprobacion"] < rule["max_con_gerente"] < rule["max_con_finanzas"]


def test_cost_increases():
    from data.demo_data import get_cost_increases_df
    df = get_cost_increases_df()
    assert len(df) > 0
    assert "impacto_estimado_mxn" in df.columns
    assert "variacion_pct" in df.columns


def test_config_imports():
    import config
    assert hasattr(config, "APP_NAME")
    assert hasattr(config, "MONEDA")
    assert hasattr(config, "ROLES")
    assert config.MONEDA == "MXN"
    assert len(config.ROLES) == 3


def test_roles_permissions():
    from config import ROLES
    assert "Analista" in ROLES
    assert "Gerente Comercial" in ROLES
    assert "Finanzas" in ROLES
    # Finanzas should have all permissions
    finanzas_perms = set(ROLES["Finanzas"]["permisos"])
    analista_perms = set(ROLES["Analista"]["permisos"])
    assert analista_perms.issubset(finanzas_perms), "Finanzas should have all Analista permissions"
