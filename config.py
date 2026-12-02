"""
Configuración de Margia — edita este archivo para cambiar textos y colores
sin necesidad de conocimientos técnicos.
"""

APP_NAME = "Margia"
APP_SUBTITLE = "Centro de Mando de Margen y Descuentos"
EMPRESA = "TORVALIA"
MONEDA = "MXN"
MONEDA_SIMBOLO = "$"

# ── Avisos persistentes ────────────────────────────────────────────────────────
AVISO_DATOS = (
    "⚠️ Datos ficticios para demostración. "
    "Las proyecciones y simulaciones son estimaciones, no garantías. "
    "Las decisiones las toma una persona."
)
AVISO_BORRADORES = (
    "📝 Borrador generado por la app. "
    "Revísalo antes de usarlo; la app no lo envía."
)
AVISO_DESCUENTOS = (
    "ℹ️ Sin registro de aprobación en los datos consultados no significa que haya una falta; "
    "requiere revisión de Finanzas y de la Dirección Comercial."
)

# ── Roles ──────────────────────────────────────────────────────────────────────
ROLES = {
    "Analista": {
        "descripcion": "Análisis de margen, alertas y simulaciones. Puede crear borradores.",
        "permisos": ["ver_alertas", "simulador", "fichas", "borradores_crear", "chat"],
    },
    "Gerente Comercial": {
        "descripcion": "Aprobar avisos y solicitudes de descuento.",
        "permisos": ["ver_alertas", "simulador", "fichas", "borradores_crear", "borradores_aprobar_gerente", "chat", "descuentos"],
    },
    "Finanzas": {
        "descripcion": "Acceso completo. Puede aprobar propuestas y gestionar usuarios.",
        "permisos": ["ver_alertas", "simulador", "fichas", "borradores_crear", "borradores_aprobar_gerente",
                     "borradores_aprobar_finanzas", "chat", "descuentos", "alzas_costos", "usuarios"],
    },
}

# ── Colores (tema claro / oscuro gestionados por Streamlit) ───────────────────
COLOR_ALERTA_CRITICA = "#E53E3E"
COLOR_ALERTA_MEDIA = "#DD6B20"
COLOR_ALERTA_BAJA = "#D69E2E"
COLOR_OK = "#38A169"
COLOR_PRIMARIO = "#2B6CB0"
COLOR_ACENTO = "#3182CE"
