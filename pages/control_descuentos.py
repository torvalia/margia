"""Control de Descuentos Sin Aprobación — identificar y gestionar descuentos no aprobados."""
import streamlit as st
import pandas as pd
import plotly.express as px
from data.demo_data import get_orders_df, get_sellers_df, DISCOUNT_POLICY
from config import MONEDA_SIMBOLO, MONEDA, AVISO_DESCUENTOS


def _fmt_mxn(val):
    return f"{MONEDA_SIMBOLO}{val:,.0f} {MONEDA}"


def render(rol: str):
    st.title("🔍 Control de Descuentos Sin Aprobación")
    st.caption(f"Política: {DISCOUNT_POLICY['fuente']}")
    st.warning(AVISO_DESCUENTOS)

    orders_df = get_orders_df()
    sellers_df = get_sellers_df()

    # Flag: sin aprobación registrada
    sin_apro = orders_df[orders_df["aprobacion_descuento"] == "Sin aprobación registrada"].copy()
    # Solo incluir donde hay descuento relevante
    sin_apro = sin_apro[sin_apro["descuento_pct"] > 0]

    # ── KPIs ──────────────────────────────────────────────────────────────────
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Pedidos sin aprobación", len(sin_apro),
              help="Descuento supera límite automático y no hay registro de aprobador")
    c2.metric("Venta asociada", _fmt_mxn(sin_apro["monto_venta"].sum()))
    c3.metric("Descuento promedio", f"{sin_apro['descuento_pct'].mean()*100:.1f}%")
    c4.metric("Margen promedio", f"{sin_apro['margen_pct'].mean()*100:.1f}%",
              delta=f"Mín: {DISCOUNT_POLICY['margen_minimo']*100:.0f}%", delta_color="inverse")

    st.divider()

    # ── Filtros ───────────────────────────────────────────────────────────────
    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1:
        vendedores = ["Todos"] + orders_df["vendedor_id"].unique().tolist()
        filtro_vend = st.selectbox("Vendedor", vendedores)
    with col_f2:
        segmentos = ["Todos"] + orders_df["segmento_cliente"].unique().tolist()
        filtro_seg = st.selectbox("Segmento cliente", segmentos)
    with col_f3:
        categorias = ["Todas"] + orders_df["categoria"].unique().tolist()
        filtro_cat = st.selectbox("Categoría", categorias)

    df_filtrado = sin_apro.copy()
    if filtro_vend != "Todos":
        df_filtrado = df_filtrado[df_filtrado["vendedor_id"] == filtro_vend]
    if filtro_seg != "Todos":
        df_filtrado = df_filtrado[df_filtrado["segmento_cliente"] == filtro_seg]
    if filtro_cat != "Todas":
        df_filtrado = df_filtrado[df_filtrado["categoria"] == filtro_cat]

    # ── Tabla detalle ─────────────────────────────────────────────────────────
    st.subheader(f"📋 Pedidos sin aprobación ({len(df_filtrado)} registros)")
    st.caption("Fuente: Pedidos últimos 90 días · Comparados contra umbrales de política vigente")

    display_cols = ["pedido_id", "fecha", "cliente_nombre", "segmento_cliente", "vendedor_id",
                    "categoria", "descuento_pct", "precio_venta", "margen_pct", "monto_venta"]

    df_display = df_filtrado[display_cols].copy()
    df_display["descuento_pct"] = df_display["descuento_pct"].apply(lambda x: f"{x*100:.1f}%")
    df_display["margen_pct"] = df_display["margen_pct"].apply(lambda x: f"{x*100:.1f}%")
    df_display["precio_venta"] = df_display["precio_venta"].apply(_fmt_mxn)
    df_display["monto_venta"] = df_display["monto_venta"].apply(_fmt_mxn)
    df_display.columns = ["Pedido", "Fecha", "Cliente", "Segmento", "Vendedor", "Categoría",
                           "Descuento %", "Precio Venta", "Margen %", "Monto Venta"]

    st.dataframe(df_display, use_container_width=True, height=300)

    st.divider()

    # ── Por vendedor ──────────────────────────────────────────────────────────
    st.subheader("📊 Descuentos sin aprobación por vendedor")
    vend_df = (sin_apro.groupby("vendedor_id")
               .agg(num_pedidos=("pedido_id", "count"),
                    monto_total=("monto_venta", "sum"),
                    desc_prom=("descuento_pct", "mean"),
                    margen_prom=("margen_pct", "mean"))
               .reset_index()
               .sort_values("num_pedidos", ascending=False))

    fig = px.bar(vend_df, x="vendedor_id", y="num_pedidos",
                 color="margen_prom",
                 color_continuous_scale=["#E53E3E", "#DD6B20", "#38A169"],
                 text="num_pedidos",
                 labels={"vendedor_id": "Vendedor", "num_pedidos": "# Pedidos", "margen_prom": "Margen prom."},
                 title="Número de pedidos sin aprobación por vendedor")
    fig.update_layout(height=280, margin=dict(l=0, r=0, t=40, b=0))
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Fuente: Pedidos últimos 90 días")

    # ── Por segmento vs política ──────────────────────────────────────────────
    st.subheader("📋 Límites de política vs. descuentos aplicados")
    st.caption(f"Reglas según: {DISCOUNT_POLICY['fuente']}")

    policy_rows = []
    for rule in DISCOUNT_POLICY["reglas"]:
        seg = rule["segmento"]
        seg_orders = sin_apro[sin_apro["segmento_cliente"] == seg]
        policy_rows.append({
            "Segmento": seg,
            "Límite auto (política)": f"{rule['max_sin_aprobacion']*100:.0f}%",
            "Límite gerente": f"{rule['max_con_gerente']*100:.0f}%",
            "Límite finanzas": f"{rule['max_con_finanzas']*100:.0f}%",
            "Pedidos sin aprobación": len(seg_orders),
            "Descuento promedio aplicado": f"{seg_orders['descuento_pct'].mean()*100:.1f}%" if len(seg_orders) > 0 else "—",
        })

    st.dataframe(pd.DataFrame(policy_rows), use_container_width=True, hide_index=True)

    if rol in ["Gerente Comercial", "Finanzas"]:
        st.divider()
        st.subheader("✅ Acción masiva (disponible para tu rol)")
        st.info("Selecciona pedidos para generar un aviso formal de revisión.")
        if st.button("📝 Generar aviso de descuentos para revisión", type="primary"):
            st.warning("📝 Borrador generado por la app. Revísalo antes de usarlo; la app no lo envía.")
            st.text_area(
                "Borrador de aviso",
                value=(
                    f"AVISO DE REVISIÓN — DESCUENTOS SIN APROBACIÓN REGISTRADA\n"
                    f"Fecha: {pd.Timestamp.now().strftime('%d/%m/%Y')}\n\n"
                    f"Se identificaron {len(df_filtrado)} pedidos en el periodo con descuentos que superan el límite automático "
                    f"según la Política {DISCOUNT_POLICY['fuente']} y no cuentan con registro de aprobación.\n\n"
                    f"Monto de venta asociado: {_fmt_mxn(df_filtrado['monto_venta'].apply(lambda x: float(str(x).replace('$','').replace(' MXN','').replace(',',''))).sum() if len(df_filtrado)>0 else 0)}\n\n"
                    f"Se solicita revisión por parte de Finanzas y la Dirección Comercial.\n\n"
                    f"NOTA: Sin registro de aprobación no implica necesariamente una falta. Requiere validación."
                ),
                height=200,
            )
