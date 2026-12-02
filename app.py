"""Margia — Centro de Mando de Margen y Descuentos para TORVALIA."""
import streamlit as st
import streamlit.components.v1 as components

from config import APP_NAME, APP_SUBTITLE, EMPRESA, AVISO_DATOS, ROLES

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title=f"{APP_NAME} · {EMPRESA}",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Theme persistence via localStorage ────────────────────────────────────────
_theme_js = """
<script>
(function() {
  var THEME_KEY = 'margia-theme';
  var saved = localStorage.getItem(THEME_KEY);
  var prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
  var theme = saved || (prefersDark ? 'dark' : 'light');
  document.documentElement.setAttribute('data-theme', theme);

  // Expose setter for Streamlit button
  window.__setMargiaTheme = function(t) {
    localStorage.setItem(THEME_KEY, t);
    document.documentElement.setAttribute('data-theme', t);
  };

  // Read back and send to Streamlit via query param approach
  if (!saved) {
    localStorage.setItem(THEME_KEY, theme);
  }
})();
</script>
"""
components.html(_theme_js, height=0)

# ── Session state defaults ─────────────────────────────────────────────────────
if "rol" not in st.session_state:
    st.session_state["rol"] = "Analista"
if "pagina" not in st.session_state:
    st.session_state["pagina"] = "Inicio"
if "tema" not in st.session_state:
    st.session_state["tema"] = "Oscuro"

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* Light theme overrides */
[data-testid="stAppViewContainer"] {
    font-family: 'Inter', 'Segoe UI', sans-serif;
}
.metric-card {
    background: var(--background-secondary, #f8fafc);
    border-radius: 10px;
    padding: 1rem 1.2rem;
    border-left: 4px solid var(--accent, #3182CE);
    margin-bottom: 0.5rem;
}
.alerta-critica { border-left-color: #E53E3E !important; }
.alerta-media   { border-left-color: #DD6B20 !important; }
.alerta-baja    { border-left-color: #D69E2E !important; }
.alerta-ok      { border-left-color: #38A169 !important; }
.badge-critica  { background:#E53E3E; color:#fff; border-radius:4px; padding:2px 8px; font-size:0.75rem; }
.badge-media    { background:#DD6B20; color:#fff; border-radius:4px; padding:2px 8px; font-size:0.75rem; }
.badge-baja     { background:#D69E2E; color:#fff; border-radius:4px; padding:2px 8px; font-size:0.75rem; }
.badge-ok       { background:#38A169; color:#fff; border-radius:4px; padding:2px 8px; font-size:0.75rem; }
.aviso-banner {
    background: #FFF3CD; color: #856404;
    border: 1px solid #FFEAA7;
    border-radius: 8px; padding: 0.6rem 1rem;
    margin-bottom: 1rem; font-size: 0.85rem;
}
.fuente-dato {
    font-size: 0.72rem; color: #718096; margin-top: 0.2rem;
}
div[data-testid="stSidebarContent"] h2 {
    margin-top: 0;
}
</style>
""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(f"## 📊 {APP_NAME}")
    st.caption(APP_SUBTITLE)
    st.divider()

    # Role selector
    rol_actual = st.selectbox(
        "👤 Rol de usuario",
        list(ROLES.keys()),
        index=list(ROLES.keys()).index(st.session_state["rol"]),
        key="rol_selector",
    )
    st.session_state["rol"] = rol_actual

    st.divider()

    # Navigation
    PAGES = [
        ("🏠", "Inicio"),
        ("🧮", "Simulador"),
        ("📈", "Alzas de Costos"),
        ("🔍", "Control de Descuentos"),
        ("📋", "Fichas de Tendencia"),
        ("📝", "Borradores y Aprobaciones"),
        ("💬", "Chat de Datos"),
    ]

    st.markdown("**Navegación**")
    for icon, page in PAGES:
        if st.button(f"{icon} {page}", use_container_width=True,
                     type="primary" if st.session_state["pagina"] == page else "secondary"):
            st.session_state["pagina"] = page
            st.rerun()

    st.divider()

    # Theme toggle
    tema_actual = st.session_state["tema"]
    if st.button("🌙 Modo Oscuro" if tema_actual == "Claro" else "☀️ Modo Claro", use_container_width=True):
        nuevo_tema = "Claro" if tema_actual == "Oscuro" else "Oscuro"
        st.session_state["tema"] = nuevo_tema
        theme_val = "light" if nuevo_tema == "Claro" else "dark"
        components.html(
            f"<script>if(window.__setMargiaTheme)window.__setMargiaTheme('{theme_val}');</script>",
            height=0,
        )

    st.divider()
    st.caption("v1.0 · Demo · TORVALIA")

# ── Persistent banner ─────────────────────────────────────────────────────────
st.markdown(f'<div class="aviso-banner">{AVISO_DATOS}</div>', unsafe_allow_html=True)

# ── Page routing ──────────────────────────────────────────────────────────────
pagina = st.session_state["pagina"]
rol = st.session_state["rol"]

if pagina == "Inicio":
    from page_modules.inicio import render
    render(rol)
elif pagina == "Simulador":
    from page_modules.simulador import render
    render(rol)
elif pagina == "Alzas de Costos":
    from page_modules.alzas_costos import render
    render(rol)
elif pagina == "Control de Descuentos":
    from page_modules.control_descuentos import render
    render(rol)
elif pagina == "Fichas de Tendencia":
    from page_modules.fichas_tendencia import render
    render(rol)
elif pagina == "Borradores y Aprobaciones":
    from page_modules.borradores import render
    render(rol)
elif pagina == "Chat de Datos":
    from page_modules.chat_datos import render
    render(rol)
