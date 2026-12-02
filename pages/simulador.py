"""Simulador ¿Qué pasa si...? — simula cambios en precios y descuentos."""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from data.demo_data import get_products_df, get_orders_df, DISCOUNT_POLICY
from config import MONEDA_SIMBOLO, MONEDA, AVISO_DATOS


def _fmt_mxn(val):
    return f"{MONEDA_SIMBOLO}{val:,.0f} {MONEDA}"


def render(rol: str):
    st.title("🧮 Simulador — ¿Qué pasa si...?")
    st.caption("Estimación del impacto de cambios en precio o descuento. Todas las cifras son proyecciones.")
    st.info(f"📊 {AVISO_DATOS}", icon=None)

    products_df = get_products_df()
    orders_df = get_orders_df()

    # ── Selección de producto ──────────────────────────────────────────────────
    st.subheader("1. Selecciona un producto")
    prod_opts = products_df["descripcion"].tolist()
    prod_sel = st.selectbox("Producto", prod_opts)
    prod_row = products_df[products_df["descripcion"] == prod_sel].iloc[0]

    costo_actual = prod_row["costo_actual"]
    precio_lista = prod_row["precio_lista"]

    c1, c2, c3 = st.columns(3)
    c1.metric("Costo actual", _fmt_mxn(costo_actual),
              help="Fuente: Catálogo de productos TORVALIA")
    c2.metric("Precio de lista", _fmt_mxn(precio_lista),
              help="Fuente: Catálogo de productos TORVALIA")
    margen_base = (precio_lista - costo_actual) / precio_lista if precio_lista > 0 else 0
    c3.metric("Margen base (sin descuento)", f"{margen_base*100:.1f}%",
              help="(Precio lista - Costo) / Precio lista")

    st.divider()

    # ── Escenario de simulación ───────────────────────────────────────────────
    st.subheader("2. Define el escenario")

    sim_col1, sim_col2 = st.columns(2)
    with sim_col1:
        st.markdown("**Cambio de costo del proveedor (%)**")
        delta_costo_pct = st.slider("Variación de costo", -20, 50, 0, 1,
                                     format="%d%%",
                                     help="Positivo = alza de costo. Negativo = reducción.")
    with sim_col2:
        st.markdown("**Descuento al cliente (%)**")
        descuento_pct = st.slider("Descuento a cliente", 0, 30, 10, 1,
                                   format="%d%%")

    nuevo_costo = costo_actual * (1 + delta_costo_pct / 100)
    precio_venta = precio_lista * (1 - descuento_pct / 100)
    nuevo_margen = (precio_venta - nuevo_costo) / precio_venta if precio_venta > 0 else 0
    margen_ptos = nuevo_margen - margen_base

    # Semáforo
    if nuevo_margen < DISCOUNT_POLICY["margen_minimo"]:
        semaforo = "🔴 BAJO MÍNIMO"
        color_semaforo = "#E53E3E"
    elif nuevo_margen < DISCOUNT_POLICY["margen_alerta"]:
        semaforo = "🟡 EN ALERTA"
        color_semaforo = "#DD6B20"
    else:
        semaforo = "🟢 ACEPTABLE"
        color_semaforo = "#38A169"

    st.divider()
    st.subheader("3. Resultado de la simulación")
    st.caption("⚠️ Proyección basada en los parámetros seleccionados. No es una garantía.")

    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Nuevo costo unitario", _fmt_mxn(nuevo_costo),
              delta=f"{delta_costo_pct:+.0f}%", delta_color="inverse")
    r2.metric("Precio de venta", _fmt_mxn(precio_venta),
              delta=f"-{descuento_pct:.0f}% desc.", delta_color="inverse")
    r3.metric("Margen proyectado", f"{nuevo_margen*100:.1f}%",
              delta=f"{margen_ptos*100:+.1f} pts", delta_color="normal")
    r4.metric("Estado", semaforo)

    # Volumen proyectado
    st.markdown("**Proyección de impacto por volumen**")
    vol_col1, vol_col2 = st.columns(2)
    with vol_col1:
        volumen = st.number_input("Unidades proyectadas (mensual)", min_value=1, value=100, step=10)
    with vol_col2:
        meses = st.number_input("Meses a proyectar", min_value=1, max_value=12, value=3)

    impacto_margen_total = (precio_venta - nuevo_costo) * volumen * meses
    impacto_vs_base = impacto_margen_total - ((precio_lista - costo_actual) * volumen * meses)

    p1, p2 = st.columns(2)
    p1.metric(f"Margen total proyectado ({meses} mes{'es' if meses > 1 else ''})",
              _fmt_mxn(impacto_margen_total), help="Proyección estimada basada en parámetros ingresados")
    p2.metric("Diferencia vs. escenario base",
              _fmt_mxn(impacto_vs_base),
              delta_color="inverse" if impacto_vs_base < 0 else "normal",
              help="Comparado con precio lista sin variación de costo")

    # Verificación de política
    st.divider()
    st.subheader("4. Verificación de política")
    st.caption(f"Reglas según: {DISCOUNT_POLICY['fuente']}")

    margen_min = DISCOUNT_POLICY["margen_minimo"]
    margen_alerta = DISCOUNT_POLICY["margen_alerta"]

    checks = [
        ("Margen ≥ mínimo (18%)", nuevo_margen >= margen_min,
         f"Margen proyectado: {nuevo_margen*100:.1f}% vs mínimo {margen_min*100:.0f}%"),
        ("Margen ≥ umbral de alerta (22%)", nuevo_margen >= margen_alerta,
         f"Margen proyectado: {nuevo_margen*100:.1f}% vs alerta {margen_alerta*100:.0f}%"),
        ("Costo cubierto", precio_venta > nuevo_costo,
         f"Precio venta {_fmt_mxn(precio_venta)} vs costo {_fmt_mxn(nuevo_costo)}"),
    ]

    for nombre, ok, detalle in checks:
        icono = "✅" if ok else "❌"
        st.markdown(f"{icono} **{nombre}** — {detalle}")

    # Visualización comparativa
    st.divider()
    st.subheader("5. Comparación de escenarios")
    fig = go.Figure()
    escenarios = ["Base\n(sin cambios)", "Simulación\nseleccionada"]
    margenes = [margen_base * 100, nuevo_margen * 100]
    colors = ["#3182CE", color_semaforo]

    fig.add_trace(go.Bar(x=escenarios, y=margenes, marker_color=colors,
                          text=[f"{m:.1f}%" for m in margenes], textposition="outside"))
    fig.add_hline(y=margen_min * 100, line_dash="dash", line_color="#E53E3E",
                  annotation_text="Mín. 18%")
    fig.add_hline(y=margen_alerta * 100, line_dash="dot", line_color="#DD6B20",
                  annotation_text="Alerta 22%")
    fig.update_layout(title="Margen bruto: escenario base vs simulación",
                      yaxis_title="Margen %", height=320,
                      margin=dict(l=0, r=0, t=40, b=0))
    st.plotly_chart(fig, use_container_width=True)
    st.caption("⚠️ Proyección estimada. Los resultados reales dependen del volumen y mezcla de ventas efectivos.")

    # Borrador
    st.divider()
    if st.button("📝 Generar borrador de propuesta", type="primary"):
        st.session_state["borrador_simulacion"] = {
            "producto": prod_sel,
            "delta_costo_pct": delta_costo_pct,
            "descuento_pct": descuento_pct,
            "nuevo_margen": nuevo_margen,
            "impacto_mxn": impacto_margen_total,
        }
        st.success("Borrador generado. Ve a **Borradores y Aprobaciones** para revisarlo.")
        st.info("📝 Borrador generado por la app. Revísalo antes de usarlo; la app no lo envía.")
