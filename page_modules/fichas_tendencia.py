"""Fichas de Tendencia — análisis de tendencias en margen y descuentos por entidad."""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from data.demo_data import get_orders_df, get_sellers_df, get_clients_df, DISCOUNT_POLICY
from config import MONEDA_SIMBOLO, MONEDA


def _fmt_mxn(val):
    return f"{MONEDA_SIMBOLO}{val:,.0f} {MONEDA}"


def render(rol: str):
    st.title("📋 Fichas de Tendencia")
    st.caption("Análisis de tendencias en margen y descuentos por vendedor, cliente o categoría")

    orders_df = get_orders_df()
    sellers_df = get_sellers_df()
    clients_df = get_clients_df()

    orders_df["fecha"] = pd.to_datetime(orders_df["fecha"])

    # ── Selector de tipo de ficha ──────────────────────────────────────────────
    tipo = st.radio("Ver ficha por:", ["Vendedor", "Cliente", "Categoría"], horizontal=True)

    st.divider()

    if tipo == "Vendedor":
        _ficha_vendedor(orders_df, sellers_df)
    elif tipo == "Cliente":
        _ficha_cliente(orders_df, clients_df)
    else:
        _ficha_categoria(orders_df)


def _ficha_vendedor(orders_df, sellers_df):
    vendedores = orders_df["vendedor_id"].unique().tolist()
    sel = st.selectbox("Selecciona vendedor", vendedores)
    df = orders_df[orders_df["vendedor_id"] == sel].copy()

    seller_info = sellers_df[sellers_df["id"] == sel].iloc[0] if sel in sellers_df["id"].values else None

    if seller_info is not None:
        st.markdown(f"### {seller_info['nombre']} — {seller_info['sucursal']}")
        st.caption(f"Meta mensual: {_fmt_mxn(seller_info['meta_mensual'])}")

    _render_ficha_comun(df, f"Vendedor: {sel}")


def _ficha_cliente(orders_df, clients_df):
    clientes = orders_df["cliente_nombre"].unique().tolist()
    sel = st.selectbox("Selecciona cliente", clientes)
    df = orders_df[orders_df["cliente_nombre"] == sel].copy()
    client_info = clients_df[clients_df["nombre"] == sel]
    if len(client_info) > 0:
        ci = client_info.iloc[0]
        st.markdown(f"### {ci['nombre']}")
        st.caption(f"Segmento: {ci['segmento']} · Vendedor: {ci['vendedor_id']}")

    _render_ficha_comun(df, f"Cliente: {sel}")


def _ficha_categoria(orders_df):
    categorias = orders_df["categoria"].unique().tolist()
    sel = st.selectbox("Selecciona categoría", categorias)
    df = orders_df[orders_df["categoria"] == sel].copy()
    st.markdown(f"### Categoría: {sel}")
    _render_ficha_comun(df, f"Categoría: {sel}")


def _render_ficha_comun(df: pd.DataFrame, titulo: str):
    if len(df) == 0:
        st.info("Sin datos para esta selección.")
        return

    # KPIs globales
    venta_total = df["monto_venta"].sum()
    margen_pct = (df["monto_venta"].sum() - df["monto_costo"].sum()) / df["monto_venta"].sum() if venta_total > 0 else 0
    desc_prom = df["descuento_pct"].mean()
    sin_apro = df[df["aprobacion_descuento"] == "Sin aprobación registrada"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Venta total", _fmt_mxn(venta_total))
    c2.metric("Margen bruto", f"{margen_pct*100:.1f}%",
              delta="🔴 Bajo mínimo" if margen_pct < DISCOUNT_POLICY["margen_minimo"] else "🟢 OK",
              delta_color="inverse" if margen_pct < DISCOUNT_POLICY["margen_minimo"] else "off")
    c3.metric("Descuento promedio", f"{desc_prom*100:.1f}%")
    c4.metric("Sin aprobación", len(sin_apro))

    st.caption(f"Fuente: Pedidos últimos 90 días · Umbral según {DISCOUNT_POLICY['fuente']}")
    st.divider()

    # Tendencia mensual
    df["mes"] = df["fecha"].dt.to_period("M").astype(str)
    tend = (df.groupby("mes")
            .agg(venta=("monto_venta", "sum"), costo=("monto_costo", "sum"),
                 desc_prom=("descuento_pct", "mean"))
            .assign(margen_pct=lambda d: (d["venta"] - d["costo"]) / d["venta"] * 100)
            .reset_index())

    col_a, col_b = st.columns(2)
    with col_a:
        fig1 = px.line(tend, x="mes", y="margen_pct", markers=True,
                       title="Tendencia de margen bruto %",
                       labels={"mes": "Mes", "margen_pct": "Margen %"})
        fig1.add_hline(y=DISCOUNT_POLICY["margen_minimo"] * 100, line_dash="dash",
                       line_color="#E53E3E", annotation_text="Mín.")
        fig1.add_hline(y=DISCOUNT_POLICY["margen_alerta"] * 100, line_dash="dot",
                       line_color="#DD6B20", annotation_text="Alerta")
        fig1.update_layout(height=280, margin=dict(l=0, r=0, t=40, b=0))
        st.plotly_chart(fig1, use_container_width=True)

    with col_b:
        fig2 = px.bar(tend, x="mes", y="desc_prom",
                      title="Descuento promedio aplicado %",
                      labels={"mes": "Mes", "desc_prom": "Descuento prom."},
                      color="desc_prom",
                      color_continuous_scale=["#38A169", "#DD6B20", "#E53E3E"])
        fig2.update_layout(height=280, margin=dict(l=0, r=0, t=40, b=0), coloraxis_showscale=False)
        st.plotly_chart(fig2, use_container_width=True)

    st.caption("Fuente: Pedidos últimos 90 días")

    # Top productos
    st.subheader("Top 5 productos por venta")
    top_prods = (df.groupby("producto_descripcion")
                 .agg(venta=("monto_venta", "sum"), margen_pct_prom=("margen_pct", "mean"))
                 .sort_values("venta", ascending=False).head(5).reset_index())
    top_prods["venta"] = top_prods["venta"].apply(_fmt_mxn)
    top_prods["margen_pct_prom"] = top_prods["margen_pct_prom"].apply(lambda x: f"{x*100:.1f}%")
    top_prods.columns = ["Producto", "Venta", "Margen prom. %"]
    st.dataframe(top_prods, use_container_width=True, hide_index=True)

    # Distribución de descuentos
    st.subheader("Distribución de descuentos aplicados")
    fig3 = px.histogram(df, x="descuento_pct", nbins=15,
                        labels={"descuento_pct": "Descuento aplicado", "count": "# Pedidos"},
                        title="Distribución de descuentos")
    fig3.update_xaxes(tickformat=".0%")
    fig3.update_layout(height=250, margin=dict(l=0, r=0, t=40, b=0))
    st.plotly_chart(fig3, use_container_width=True)
    st.caption(f"Fuente: Pedidos últimos 90 días · {titulo}")
