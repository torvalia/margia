"""
POL-FIN-004 v3.2 — Política de Márgenes y Descuentos de Torvalia.
Todas las reglas se leen aquí; ningún umbral está escrito en otra parte.
"""

POLICY_VERSION = "POL-FIN-004 v3.2"

# §2.1 — Piso de margen bruto mínimo aceptable
MARGIN_FLOOR_PCT = 18.0  # %

# §2.2 — Umbral de alza de costo que activa revisión de lista
COST_INCREASE_THRESHOLD_PCT = 5.0  # %

# §2.3 — Plazos operativos
NOTICE_BUSINESS_DAYS = 5   # días hábiles para emitir aviso de alza
LIST_REVIEW_DAYS = 30       # días calendario para revisar lista de precios

# §3 — Niveles de aprobación de descuentos (máximo descuento sin escalar)
DISCOUNT_LEVELS = [
    {"role": "Vendedor",          "max_pct": 5.0,  "ref": "§3.1"},
    {"role": "Gerente Comercial", "max_pct": 12.0, "ref": "§3.2"},
    {"role": "Director Comercial","max_pct": 20.0, "ref": "§3.3"},
    {"role": "Finanzas",          "max_pct": 99.0, "ref": "§3.4"},
]

# §4 — Severidad de alzas de costo
SEVERITY_THRESHOLDS = [
    {"label": "Crítica",  "min_pct": 20.0, "color": "#dc2626", "ref": "§4.3"},
    {"label": "Alta",     "min_pct": 10.0, "color": "#f97316", "ref": "§4.2"},
    {"label": "Media",    "min_pct":  5.0, "color": "#eab308", "ref": "§4.1"},
]


def get_severity(increase_pct: float) -> dict:
    for s in SEVERITY_THRESHOLDS:
        if increase_pct >= s["min_pct"]:
            return s
    return {"label": "Baja", "min_pct": 0.0, "color": "#22c55e", "ref": "§4.0"}


def get_discount_level(discount_pct: float) -> dict:
    """Return the minimum role that can approve this discount."""
    for level in DISCOUNT_LEVELS:
        if discount_pct <= level["max_pct"]:
            return level
    return DISCOUNT_LEVELS[-1]


def as_dict() -> dict:
    """Return all policy rules as a serialisable dict for the /policy endpoint."""
    return {
        "version": POLICY_VERSION,
        "rules": [
            {
                "ref": "§2.1",
                "name": "Piso de margen bruto",
                "value": MARGIN_FLOOR_PCT,
                "unit": "%",
                "description": "Margen bruto mínimo aceptable por línea de pedido.",
            },
            {
                "ref": "§2.2",
                "name": "Umbral de alza de costo",
                "value": COST_INCREASE_THRESHOLD_PCT,
                "unit": "%",
                "description": "Alza de costo del proveedor que activa revisión obligatoria de lista.",
            },
            {
                "ref": "§2.3a",
                "name": "Plazo de aviso (días hábiles)",
                "value": NOTICE_BUSINESS_DAYS,
                "unit": "días hábiles",
                "description": "Plazo para emitir aviso formal al cliente tras detectar alza.",
            },
            {
                "ref": "§2.3b",
                "name": "Revisión de lista (días calendario)",
                "value": LIST_REVIEW_DAYS,
                "unit": "días",
                "description": "Plazo máximo para actualizar la lista de precios.",
            },
            *[
                {
                    "ref": lvl["ref"],
                    "name": f"Descuento máximo — {lvl['role']}",
                    "value": lvl["max_pct"],
                    "unit": "%",
                    "description": f"Descuento máximo que puede autorizar {lvl['role']} sin escalar.",
                }
                for lvl in DISCOUNT_LEVELS[:-1]
            ],
        ],
    }
