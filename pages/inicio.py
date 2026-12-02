"""Página de Inicio — Bandeja de alertas priorizadas por impacto financiero."""
import streamlit as st
import pandas as pd
import plotly.express as px
from data.demo_data import get_orders_df, get_kpi_summary, get_cost_increases_df, DISCOUNT_POLICY
from config import MONEDA_SIMBOLO, MONEDA, COLOR_ALERTA_CRITICA, COLOR_ALERTA_MEDIA, COLOR_OK


def _fmt_mxn(val):
    return f"{MONEDA_SIMBOLO}{val:,.0f} {MONEDA}"


def render(rol: str):
    st.title("🏠 Inicio — Bandeja de Alertas")
    st.caption(f"Fuente: Pedidos de los últimos 90 días · Política: {DISCOUNT_POLICY['fuente']}")

    orders_df = get_orders_df()
    kpi = get_kpi_summary(orders_df)

    # ── KPIs ──────────────────────────────────────────────────────────────────
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Venta Total (90 días)", _fmt_mxn(kpi["total_venta_mxn"]),
                help="Suma de monto_venta de todos los pedidos del periodo")
    col2.metric("Margen Bruto", f"{kpi['margen_bruto_pct']*100:.1f}%",
                delta=f"{_fmt_mxn(kpi['margen_bruto_mxn'])}",
                delta_color="normal",
                help="(Venta - Costo) / Venta")
    col3.metric("Pedidos bajo margen mínimo", kpi["pedidos_bajo_margen"],
                delta=f"Impacto: {_fmt_mxn(kpi['impacto_bajo_margen_mxn'])}",
                delta_color="inverse",
                help=f"Margen mínimo = {DISCOUNT_POLICY['margen_minimo']*100:.0f}% según política")
    col4.metric("Descuentos sin aprobación", kpi["descuentos_sin_aprobacion"],
                delta=f"Venta asociada: {_fmt_mxn(kpi['impacto_sin_aprobacion_mxn'])}",
                delta_color="inverse",
                help="Pedidos donde el descuento supera el límite automático y no hay registro de aprobación")

    st.divider()

    # ── Alertas priorizadas ───────────────────────────────────────────────────
    st.subheader("🚨 Alertas priorizadas por impacto financiero")

    alerts = _build_alerts(orders_df, kpi)
    if not alerts:
        st.success("✅ No hay alertas activas en este momento.")
        return

    for a in alerts:
        with st.container():
            sev_class = {"Crítica": "alerta-critica", "Media": "alerta-media", "Baja": "alerta-baja"}.get(a["severidad"], "")
            badge_class = {"Crítica": "badge-critica", "Media": "badge-media", "Baja": "badge-baja"}.get(a["severidad"], "")
            st.markdown(
                f'<div class="metric-card {sev_class}">'
                f'<span class="{badge_class}">{a["severidad"]}</span> &nbsp; '
                f'<strong>{a["titulo"]}</strong><br/>'
                f'<span style="font-size:0.9rem">{a["descripcion"]}</span><br/>'
                f'<strong>Impacto estimado:</strong> {_fmt_mxn(abs(a["impacto_mxn"]))} &nbsp;|&nbsp; '
                f'<span class="fuente-dato">Fuente: {a["fuente"]}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
            c1, c2, c3 = st.columns([1, 1, 4])
            with c1:
                if st.button("🔍 Ver detalle", key=f"det_{a['id']}"):
                    st.session_state[f"alerta_detalle_{a['id']}"] = True
            with c2:
                if st.button("🧮 Simular", key=f"sim_{a['id']}"):
                    st.session_state["pagina"] = "Simulador"
                    st.rerun()

            if st.session_state.get(f"alerta_detalle_{a['id']}", False):
                with st.expander("Detalle de la alerta", expanded=True):
                    st.write(a.get("detalle", "Sin detalle adicional."))
                    if "df_detalle" in a:
                        st.dataframe(a["df_detalle"], use_container_width=True)

    st.divider()

    # ── Margen por categoría ──────────────────────────────────────────────────
    st.subheader("📊 Margen bruto por categoría de producto")
    cat_df = (orders_df.groupby("categoria")
              .agg(venta=("monto_venta", "sum"), costo=("monto_costo", "sum"))
              .assign(margen_pct=lambda d: (d["venta"] - d["costo"]) / d["venta"] * 100)
              .reset_index()
              .sort_values("margen_pct"))

    fig = px.bar(cat_df, x="margen_pct", y="categoria", orientation="h",
                 color="margen_pct",
                 color_continuous_scale=["#E53E3E", "#DD6B20", "#38A169"],
                 labels={"margen_pct": "Margen %", "categoria": "Categoría"},
                 title="Margen bruto % por categoría (últimos 90 días)")
    fig.add_vline(x=DISCOUNT_POLICY["margen_minimo"] * 100, line_dash="dash",
                  line_color="#E53E3E", annotation_text="Mín. 18%")
    fig.add_vline(x=DISCOUNT_POLICY["margen_alerta"] * 100, line_dash="dot",
                  line_color="#DD6B20", annotation_text="Alerta 22%")
    fig.update_layout(height=350, margin=dict(l=0, r=0, t=40, b=0), coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)
    st.caption(f"Fuente: Pedidos últimos 90 días · Umbral según {DISCOUNT_POLICY['fuente']}")


def _build_alerts(orders_df, kpi):
    alerts = []

    # 1. Margen global bajo
    if kpi["margen_bruto_pct"] < DISCOUNT_POLICY["margen_minimo"]:
        alerts.append({
            "id": "A001", "severidad": "Crítica",
            "titulo": "Margen global por debajo del mínimo",
            "descripcion": f"El margen bruto global es {kpi['margen_bruto_pct']*100:.1f}%, por debajo del mínimo de {DISCOUNT_POLICY['margen_minimo']*100:.0f}%.",
            "impacto_mxn": kpi["margen_bruto_mxn"],
            "fuente": DISCOUNT_POLICY["fuente"],
            "detalle": f"Margen bruto: {_fmt_mxn(kpi['margen_bruto_mxn'])} | Venta total: {_fmt_mxn(kpi['total_venta_mxn'])}",
        })

    # 2. Descuentos sin aprobación
    sin_apro = orders_df[orders_df["aprobacion_descuento"] == "Sin aprobación registrada"]
    if len(sin_apro) > 0:
        impacto = sin_apro["monto_venta"].sum()
        alerts.append({
            "id": "A002", "severidad": "Crítica" if len(sin_apro) > 20 else "Media",
            "titulo": f"{len(sin_apro)} pedidos con descuento sin aprobación registrada",
            "descripcion": "Descuentos que superan el límite automático según la política vigente.",
            "impacto_mxn": impacto,
            "fuente": DISCOUNT_POLICY["fuente"],
            "detalle": "Revisar con Finanzas y Dirección Comercial. Sin registro no implica falta.",
            "df_detalle": sin_apro[["pedido_id", "fecha", "cliente_nombre", "descuento_pct",
                                     "precio_venta", "margen_pct", "vendedor_id"]].head(20),
        })

    # 3. Pedidos bajo margen mínimo
    bajo_margen = orders_df[orders_df["margen_pct"] < DISCOUNT_POLICY["margen_minimo"]]
    if len(bajo_margen) > 0:
        impacto = bajo_margen["margen_mxn"].sum()
        alerts.append({
            "id": "A003", "severidad": "Media",
            "titulo": f"{len(bajo_margen)} pedidos con margen por debajo del {DISCOUNT_POLICY['margen_minimo']*100:.0f}%",
            "descripcion": "Pedidos donde el margen bruto es menor al mínimo establecido en la política.",
            "impacto_mxn": impacto,
            "fuente": DISCOUNT_POLICY["fuente"],
            "detalle": "Causas posibles: descuentos excesivos o alzas de costo no reflejadas en precio.",
            "df_detalle": bajo_margen[["pedido_id", "fecha", "cliente_nombre", "descuento_pct",
                                        "margen_pct", "margen_mxn", "categoria"]].head(20),
        })

    # 4. Categorías en alerta
    cat_df = (orders_df.groupby("categoria")
              .agg(venta=("monto_venta", "sum"), costo=("monto_costo", "sum"))
              .assign(margen_pct=lambda d: (d["venta"] - d["costo"]) / d["venta"]))
    cat_alerta = cat_df[cat_df["margen_pct"] < DISCOUNT_POLICY["margen_alerta"]]
    for cat, row in cat_alerta.iterrows():
        alerts.append({
            "id": f"A004_{cat}", "severidad": "Baja",
            "titulo": f"Categoría '{cat}' con margen en zona de alerta ({row['margen_pct']*100:.1f}%)",
            "descripcion": f"El margen de {cat} está por debajo del umbral de alerta del {DISCOUNT_POLICY['margen_alerta']*100:.0f}%.",
            "impacto_mxn": row["venta"] - row["costo"],
            "fuente": DISCOUNT_POLICY["fuente"],
        })

    # Sort by impact
    alerts.sort(key=lambda x: abs(x["impacto_mxn"]), reverse=True)
    return alerts


def _fmt_mxn(val):
    from config import MONEDA_SIMBOLO, MONEDA
    return f"{MONEDA_SIMBOLO}{val:,.0f} {MONEDA}"
