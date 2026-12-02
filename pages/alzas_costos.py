"""Gestión de Alzas de Costos — detectar, medir, revisar y proponer acciones."""
import streamlit as st
import pandas as pd
import plotly.express as px
from data.demo_data import get_cost_increases_df, get_orders_df, get_products_df, DISCOUNT_POLICY
from config import MONEDA_SIMBOLO, MONEDA, AVISO_BORRADORES


def _fmt_mxn(val):
    return f"{MONEDA_SIMBOLO}{val:,.0f} {MONEDA}"


def _fmt_pct(val):
    return f"{val*100:.1f}%"


def render(rol: str):
    st.title("📈 Gestión de Alzas de Costos")
    st.caption("Flujo: Detección → Medición → Revisión → Propuesta de acción")

    ci_df = get_cost_increases_df()
    orders_df = get_orders_df()
    products_df = get_products_df()

    # ── Resumen ───────────────────────────────────────────────────────────────
    total_impacto = ci_df["impacto_estimado_mxn"].sum()
    pendientes = ci_df[ci_df["estado"] == "Pendiente de acción"]

    c1, c2, c3 = st.columns(3)
    c1.metric("Alzas detectadas (60 días)", len(ci_df),
              help="Fuente: Historial de cambios de costo del catálogo")
    c2.metric("Pendientes de acción", len(pendientes),
              delta=f"Impacto: {_fmt_mxn(pendientes['impacto_estimado_mxn'].sum())}",
              delta_color="inverse")
    c3.metric("Impacto total estimado", _fmt_mxn(total_impacto),
              help="Proyección basada en volumen histórico 60 días")

    st.divider()

    # ── Lista de alzas ────────────────────────────────────────────────────────
    st.subheader("🔍 Alzas de costo detectadas")
    estado_opts = ["Todos"] + ci_df["estado"].unique().tolist()
    filtro_estado = st.selectbox("Filtrar por estado", estado_opts)
    df_show = ci_df if filtro_estado == "Todos" else ci_df[ci_df["estado"] == filtro_estado]

    for _, row in df_show.iterrows():
        sev = "alerta-critica" if row["variacion_pct"] > 0.15 else "alerta-media" if row["variacion_pct"] > 0.07 else "alerta-baja"
        badge = "Crítica" if row["variacion_pct"] > 0.15 else "Alta" if row["variacion_pct"] > 0.07 else "Media"
        badge_cls = "badge-critica" if badge == "Crítica" else "badge-media" if badge == "Alta" else "badge-baja"

        with st.container():
            st.markdown(
                f'<div class="metric-card {sev}">'
                f'<span class="{badge_cls}">{badge}</span> &nbsp; '
                f'<strong>{row["producto_desc"]}</strong> — {row["proveedor"]}<br/>'
                f'Costo: <strong>{_fmt_mxn(row["costo_anterior"])}</strong> → '
                f'<strong>{_fmt_mxn(row["costo_nuevo"])}</strong> '
                f'(<strong>+{row["variacion_pct"]*100:.1f}%</strong>)<br/>'
                f'<span style="font-size:0.85rem">Causa: {row["causa"]}</span><br/>'
                f'Estado: <em>{row["estado"]}</em> &nbsp;|&nbsp; '
                f'Fecha: {row["fecha"]} &nbsp;|&nbsp; '
                f'<span class="fuente-dato">Impacto estimado: {_fmt_mxn(row["impacto_estimado_mxn"])}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )

            col1, col2, col3 = st.columns([1, 1, 1])
            with col1:
                if st.button("📊 Ver impacto en margen", key=f"imp_{row['id']}"):
                    st.session_state[f"show_impact_{row['id']}"] = True
            with col2:
                if st.button("📝 Generar propuesta", key=f"prop_{row['id']}"):
                    st.session_state[f"prop_{row['id']}"] = True
            with col3:
                if st.button("🧮 Simular ajuste de precio", key=f"sim_{row['id']}"):
                    st.session_state["pagina"] = "Simulador"
                    st.rerun()

            # Impact detail
            if st.session_state.get(f"show_impact_{row['id']}", False):
                with st.expander("Impacto en margen — proyección estimada", expanded=True):
                    prod_data = orders_df[orders_df["producto_id"] == row["producto_id"]]
                    if len(prod_data) == 0:
                        st.info("Sin pedidos recientes para este producto en el periodo.")
                    else:
                        vol_mensual = len(prod_data) / 3  # 90 días ≈ 3 meses
                        precio_prom = prod_data["precio_venta"].mean()
                        margen_actual = (precio_prom - row["costo_anterior"]) / precio_prom if precio_prom > 0 else 0
                        margen_nuevo = (precio_prom - row["costo_nuevo"]) / precio_prom if precio_prom > 0 else 0
                        col_a, col_b, col_c = st.columns(3)
                        col_a.metric("Margen actual", f"{margen_actual*100:.1f}%")
                        col_b.metric("Margen con nuevo costo", f"{margen_nuevo*100:.1f}%",
                                     delta=f"{(margen_nuevo-margen_actual)*100:+.1f} pts", delta_color="inverse")
                        col_c.metric("¿Bajo mínimo?",
                                     "🔴 Sí" if margen_nuevo < DISCOUNT_POLICY["margen_minimo"] else "🟢 No")
                        st.caption(f"⚠️ Proyección estimada. Precio promedio venta: {_fmt_mxn(precio_prom)} · Fuente: Pedidos últimos 90 días")

            # Draft proposal
            if st.session_state.get(f"prop_{row['id']}", False):
                with st.expander("Borrador de propuesta de ajuste", expanded=True):
                    st.warning(AVISO_BORRADORES)
                    ajuste_pct = st.slider(
                        "Ajuste de precio sugerido (%)",
                        min_value=0, max_value=30,
                        value=int(row["variacion_pct"] * 100),
                        key=f"ajuste_slider_{row['id']}",
                    )
                    prop_text = (
                        f"**Propuesta de Ajuste de Precio — Borrador**\n\n"
                        f"**Producto:** {row['producto_desc']}\n\n"
                        f"**Proveedor:** {row['proveedor']}\n\n"
                        f"**Alza de costo:** {_fmt_mxn(row['costo_anterior'])} → {_fmt_mxn(row['costo_nuevo'])} (+{row['variacion_pct']*100:.1f}%)\n\n"
                        f"**Causa:** {row['causa']}\n\n"
                        f"**Ajuste de precio propuesto:** +{ajuste_pct}%\n\n"
                        f"**Impacto estimado en margen:** Proyección, revisar con Finanzas.\n\n"
                        f"*Generado por Margia el {pd.Timestamp.now().strftime('%d/%m/%Y')}. "
                        f"Revisión requerida antes de implementar.*"
                    )
                    st.markdown(prop_text)
                    if st.button("💾 Guardar en Borradores", key=f"save_{row['id']}"):
                        st.success("Borrador guardado. Ve a Borradores y Aprobaciones para enviarlo a revisión.")

    st.divider()

    # ── Gráfica de impacto ────────────────────────────────────────────────────
    st.subheader("📊 Impacto estimado por alza de costo")
    fig = px.bar(ci_df.sort_values("impacto_estimado_mxn", ascending=True),
                 x="impacto_estimado_mxn", y="producto_desc", orientation="h",
                 color="variacion_pct",
                 color_continuous_scale=["#38A169", "#DD6B20", "#E53E3E"],
                 labels={"impacto_estimado_mxn": "Impacto estimado (MXN)", "producto_desc": "Producto",
                         "variacion_pct": "Variación %"},
                 title="Impacto estimado por producto (MXN)")
    fig.update_layout(height=300, margin=dict(l=0, r=0, t=40, b=0))
    st.plotly_chart(fig, use_container_width=True)
    st.caption("⚠️ Proyección estimada. Fuente: Historial de cambios de costo · Volumen basado en pedidos últimos 90 días")
