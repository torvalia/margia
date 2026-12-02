"""Chat de Datos — interfaz conversacional para consultas en lenguaje natural."""
import streamlit as st
import pandas as pd
from data.demo_data import (get_orders_df, get_sellers_df, get_clients_df,
                             get_products_df, get_cost_increases_df, get_kpi_summary, DISCOUNT_POLICY)
from config import MONEDA_SIMBOLO, MONEDA


def _fmt_mxn(val):
    return f"{MONEDA_SIMBOLO}{val:,.0f} {MONEDA}"


# Simple keyword-based query engine over demo data
def _query_engine(pregunta: str) -> str:
    p = pregunta.lower().strip()
    orders_df = get_orders_df()
    kpi = get_kpi_summary(orders_df)

    # Margen global
    if any(w in p for w in ["margen global", "margen total", "margen general", "margen bruto"]):
        return (
            f"**Margen bruto global (últimos 90 días):** {kpi['margen_bruto_pct']*100:.1f}%\n\n"
            f"- Venta total: {_fmt_mxn(kpi['total_venta_mxn'])}\n"
            f"- Margen en MXN: {_fmt_mxn(kpi['margen_bruto_mxn'])}\n"
            f"- Mínimo según política: {DISCOUNT_POLICY['margen_minimo']*100:.0f}%\n\n"
            f"*Fuente: Pedidos últimos 90 días · Política: {DISCOUNT_POLICY['fuente']}*"
        )

    # Descuentos sin aprobación
    if any(w in p for w in ["sin aprobación", "sin aprobacion", "descuentos no aprobados", "descuento sin"]):
        sin_apro = orders_df[orders_df["aprobacion_descuento"] == "Sin aprobación registrada"]
        return (
            f"**Pedidos con descuento sin aprobación registrada:** {len(sin_apro)}\n\n"
            f"- Monto de venta asociado: {_fmt_mxn(sin_apro['monto_venta'].sum())}\n"
            f"- Descuento promedio: {sin_apro['descuento_pct'].mean()*100:.1f}%\n"
            f"- Margen promedio: {sin_apro['margen_pct'].mean()*100:.1f}%\n\n"
            f"⚠️ Sin registro de aprobación no implica necesariamente una falta. Requiere revisión de Finanzas.\n\n"
            f"*Fuente: Pedidos últimos 90 días*"
        )

    # Vendedor con menor margen
    if any(w in p for w in ["vendedor", "vendedores"]) and any(w in p for w in ["menor margen", "bajo margen", "peor margen"]):
        vend_df = (orders_df.groupby("vendedor_id")
                   .agg(venta=("monto_venta", "sum"), costo=("monto_costo", "sum"))
                   .assign(margen_pct=lambda d: (d["venta"] - d["costo"]) / d["venta"] * 100)
                   .sort_values("margen_pct"))
        peor = vend_df.iloc[0]
        return (
            f"**Vendedor con menor margen:** {peor.name}\n\n"
            f"- Margen bruto: {peor['margen_pct']:.1f}%\n"
            f"- Venta total: {_fmt_mxn(peor['venta'])}\n\n"
            f"*Fuente: Pedidos últimos 90 días*"
        )

    # Cliente con mayor descuento
    if any(w in p for w in ["cliente", "clientes"]) and any(w in p for w in ["mayor descuento", "más descuento", "mas descuento"]):
        cli_df = (orders_df.groupby("cliente_nombre")
                  .agg(desc_prom=("descuento_pct", "mean"), venta=("monto_venta", "sum"))
                  .sort_values("desc_prom", ascending=False))
        top = cli_df.iloc[0]
        return (
            f"**Cliente con mayor descuento promedio:** {top.name}\n\n"
            f"- Descuento promedio: {top['desc_prom']*100:.1f}%\n"
            f"- Venta total: {_fmt_mxn(top['venta'])}\n\n"
            f"*Fuente: Pedidos últimos 90 días*"
        )

    # Alzas de costo
    if any(w in p for w in ["alzas", "alza", "costo proveedor", "costos", "incremento de costo"]):
        ci_df = get_cost_increases_df()
        pendientes = ci_df[ci_df["estado"] == "Pendiente de acción"]
        return (
            f"**Alzas de costo detectadas (últimos 60 días):** {len(ci_df)}\n\n"
            f"- Pendientes de acción: {len(pendientes)}\n"
            f"- Impacto total estimado: {_fmt_mxn(ci_df['impacto_estimado_mxn'].sum())}\n\n"
            f"Alzas con mayor impacto:\n"
            + "\n".join([f"- {r['producto_desc']}: +{r['variacion_pct']*100:.1f}% ({_fmt_mxn(r['impacto_estimado_mxn'])})"
                         for _, r in ci_df.sort_values('impacto_estimado_mxn', ascending=False).head(3).iterrows()])
            + f"\n\n*Fuente: Historial de cambios de costo*"
        )

    # Categoría con menor margen
    if any(w in p for w in ["categoría", "categoria"]) and any(w in p for w in ["menor", "bajo", "peor"]):
        cat_df = (orders_df.groupby("categoria")
                  .agg(venta=("monto_venta", "sum"), costo=("monto_costo", "sum"))
                  .assign(margen_pct=lambda d: (d["venta"] - d["costo"]) / d["venta"] * 100)
                  .sort_values("margen_pct"))
        peor_cat = cat_df.iloc[0]
        return (
            f"**Categoría con menor margen:** {peor_cat.name}\n\n"
            f"- Margen bruto: {peor_cat['margen_pct']:.1f}%\n"
            f"- Venta total: {_fmt_mxn(peor_cat['venta'])}\n\n"
            f"*Fuente: Pedidos últimos 90 días*"
        )

    # Política de descuentos
    if any(w in p for w in ["política", "politica", "reglas", "límites", "limites", "máximo descuento"]):
        resp = f"**Política de descuentos vigente**\n*{DISCOUNT_POLICY['fuente']}*\n\n"
        for r in DISCOUNT_POLICY["reglas"]:
            resp += (f"**Segmento {r['segmento']}:** Automático hasta {r['max_sin_aprobacion']*100:.0f}% · "
                     f"Con Gerente hasta {r['max_con_gerente']*100:.0f}% · "
                     f"Con Finanzas hasta {r['max_con_finanzas']*100:.0f}%\n\n")
        resp += f"**Margen mínimo:** {DISCOUNT_POLICY['margen_minimo']*100:.0f}% | **Margen de alerta:** {DISCOUNT_POLICY['margen_alerta']*100:.0f}%"
        return resp

    # Resumen general / ayuda
    if any(w in p for w in ["resumen", "summary", "kpi", "general", "total"]):
        return (
            f"**Resumen general — últimos 90 días**\n\n"
            f"- Venta total: {_fmt_mxn(kpi['total_venta_mxn'])}\n"
            f"- Margen bruto: {kpi['margen_bruto_pct']*100:.1f}% ({_fmt_mxn(kpi['margen_bruto_mxn'])})\n"
            f"- Pedidos totales: {kpi['num_pedidos']:,}\n"
            f"- Pedidos bajo margen mínimo: {kpi['pedidos_bajo_margen']}\n"
            f"- Descuentos sin aprobación: {kpi['descuentos_sin_aprobacion']}\n\n"
            f"*Fuente: Pedidos últimos 90 días · Política: {DISCOUNT_POLICY['fuente']}*"
        )

    # Default / ayuda
    return (
        "No encontré una respuesta directa para esa consulta en los datos disponibles.\n\n"
        "Puedo responder preguntas como:\n"
        "- *¿Cuál es el margen bruto global?*\n"
        "- *¿Cuántos descuentos sin aprobación hay?*\n"
        "- *¿Cuál es el vendedor con menor margen?*\n"
        "- *¿Cuál es la categoría con menor margen?*\n"
        "- *¿Qué alzas de costo hay pendientes?*\n"
        "- *¿Cuál es la política de descuentos?*\n"
        "- *Resumen general*\n\n"
        "*Nota: Este chat trabaja con datos de demostración. Las respuestas se basan en datos ficticios.*"
    )


def render(rol: str):
    st.title("💬 Chat de Datos")
    st.caption("Consultas en lenguaje natural sobre los datos de TORVALIA. Respuestas basadas en datos de demostración.")
    st.info("💡 Este chat responde consultas sobre margen, descuentos, costos y política. No envía acciones automáticas.")

    # Init chat history
    if "chat_history" not in st.session_state:
        st.session_state["chat_history"] = [
            {"role": "assistant",
             "content": (
                 "¡Hola! Soy el asistente de datos de **Margia**. "
                 "Puedo responderte consultas sobre margen, descuentos, alzas de costo y la política de TORVALIA.\n\n"
                 "¿Qué quieres saber?"
             )}
        ]

    # Display history
    for msg in st.session_state["chat_history"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Input
    if prompt := st.chat_input("Escribe tu consulta aquí..."):
        # Add user message
        st.session_state["chat_history"].append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        # Generate response
        response = _query_engine(prompt)
        st.session_state["chat_history"].append({"role": "assistant", "content": response})
        with st.chat_message("assistant"):
            st.markdown(response)
            st.caption("⚠️ Datos ficticios para demostración. No son datos reales de TORVALIA.")

    # Suggested questions
    st.divider()
    st.markdown("**Consultas sugeridas:**")
    sugerencias = [
        "¿Cuál es el margen bruto global?",
        "¿Cuántos descuentos sin aprobación hay?",
        "¿Qué alzas de costo hay pendientes?",
        "¿Cuál es la política de descuentos?",
        "Resumen general",
    ]
    cols = st.columns(len(sugerencias))
    for i, sug in enumerate(sugerencias):
        with cols[i]:
            if st.button(sug, key=f"sug_{i}", use_container_width=True):
                st.session_state["chat_history"].append({"role": "user", "content": sug})
                response = _query_engine(sug)
                st.session_state["chat_history"].append({"role": "assistant", "content": response})
                st.rerun()

    if st.button("🗑️ Limpiar conversación"):
        st.session_state["chat_history"] = [
            {"role": "assistant", "content": "Conversación reiniciada. ¿En qué puedo ayudarte?"}
        ]
        st.rerun()
