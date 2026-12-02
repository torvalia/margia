"""Borradores y Aprobaciones — gestión de propuestas con flujo de revisión."""
import streamlit as st
import pandas as pd
from data.demo_data import get_drafts_df, DISCOUNT_POLICY
from config import MONEDA_SIMBOLO, MONEDA, AVISO_BORRADORES, ROLES


def _fmt_mxn(val):
    return f"{MONEDA_SIMBOLO}{val:,.0f} {MONEDA}"


def render(rol: str):
    st.title("📝 Borradores y Aprobaciones")
    st.warning(AVISO_BORRADORES)
    st.caption("Gestión de propuestas generadas en el sistema. La app no envía ningún borrador automáticamente.")

    drafts_df = get_drafts_df()
    permisos = ROLES[rol]["permisos"]

    # ── Resumen ───────────────────────────────────────────────────────────────
    total = len(drafts_df)
    pendientes = len(drafts_df[drafts_df["estado"].str.contains("Pendiente")])
    aprobados = len(drafts_df[drafts_df["estado"].str.contains("Aprobado")])

    c1, c2, c3 = st.columns(3)
    c1.metric("Total borradores", total)
    c2.metric("Pendientes de revisión", pendientes)
    c3.metric("Aprobados", aprobados)

    st.divider()

    # ── Filtros ───────────────────────────────────────────────────────────────
    col_f1, col_f2 = st.columns(2)
    with col_f1:
        tipos = ["Todos"] + drafts_df["tipo"].unique().tolist()
        filtro_tipo = st.selectbox("Tipo", tipos)
    with col_f2:
        estados = ["Todos"] + drafts_df["estado"].unique().tolist()
        filtro_estado = st.selectbox("Estado", estados)

    df_show = drafts_df.copy()
    if filtro_tipo != "Todos":
        df_show = df_show[df_show["tipo"] == filtro_tipo]
    if filtro_estado != "Todos":
        df_show = df_show[df_show["estado"] == filtro_estado]

    # ── Lista de borradores ───────────────────────────────────────────────────
    for _, row in df_show.iterrows():
        estado_color = {
            "Borrador": "alerta-baja",
            "Pendiente aprobación Gerente": "alerta-media",
            "Pendiente revisión Analista": "alerta-baja",
            "Aprobado por Finanzas": "alerta-ok",
        }.get(row["estado"], "")

        with st.container():
            st.markdown(
                f'<div class="metric-card {estado_color}">'
                f'<strong>{row["id"]}</strong> — {row["tipo"]}<br/>'
                f'<span style="font-size:0.9rem">{row["descripcion"]}</span><br/>'
                f'Estado: <em>{row["estado"]}</em> &nbsp;|&nbsp; '
                f'Creado por: {row["creado_por"]} &nbsp;|&nbsp; '
                f'Fecha: {row["fecha_creacion"]}<br/>'
                f'<span class="fuente-dato">Impacto estimado: {_fmt_mxn(abs(row["impacto_estimado_mxn"]))}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )

            col1, col2, col3 = st.columns([1, 1, 2])
            with col1:
                if st.button("🔍 Ver borrador", key=f"ver_{row['id']}"):
                    st.session_state[f"ver_borrador_{row['id']}"] = not st.session_state.get(f"ver_borrador_{row['id']}", False)

            # Approval actions based on role
            if "borradores_aprobar_gerente" in permisos and "Gerente" in row["estado"]:
                with col2:
                    if st.button("✅ Aprobar (Gerente)", key=f"apr_g_{row['id']}"):
                        st.success(f"Acción registrada: {row['id']} aprobado por Gerente Comercial. (Demo: no modifica datos)")
            elif "borradores_aprobar_finanzas" in permisos and "Finanzas" in row["estado"]:
                with col2:
                    if st.button("✅ Aprobar (Finanzas)", key=f"apr_f_{row['id']}"):
                        st.success(f"Acción registrada: {row['id']} aprobado por Finanzas. (Demo: no modifica datos)")

            if st.session_state.get(f"ver_borrador_{row['id']}", False):
                with st.expander("Contenido del borrador", expanded=True):
                    st.warning(AVISO_BORRADORES)
                    st.markdown(f"""
**ID:** {row['id']}
**Tipo:** {row['tipo']}
**Descripción:** {row['descripcion']}
**Estado:** {row['estado']}
**Creado por:** {row['creado_por']}
**Fecha creación:** {row['fecha_creacion']}
**Impacto estimado:** {_fmt_mxn(abs(row['impacto_estimado_mxn']))}

---
*Este borrador fue generado por Margia para revisión interna. No representa una decisión final.*
*Revísalo antes de compartirlo o implementarlo. La app no lo envía automáticamente.*
                    """)

                    if rol == "Analista":
                        st.info("Para aprobar este borrador, se requiere rol Gerente Comercial o Finanzas.")

    # ── Nuevo borrador manual ─────────────────────────────────────────────────
    st.divider()
    st.subheader("➕ Crear nuevo borrador")
    if "borradores_crear" in permisos:
        with st.form("nuevo_borrador"):
            tipo_nuevo = st.selectbox("Tipo", ["Ajuste de precio", "Aviso de descuento", "Reporte de alerta", "Otro"])
            descripcion_nueva = st.text_area("Descripción", placeholder="Describe el propósito de este borrador...")
            impacto_nuevo = st.number_input("Impacto estimado (MXN)", value=0.0, step=1000.0)
            submitted = st.form_submit_button("💾 Crear borrador")
            if submitted:
                st.success("Borrador creado (demo — no persiste entre sesiones).")
                st.warning(AVISO_BORRADORES)
    else:
        st.info("Tu rol actual no tiene permisos para crear borradores.")
