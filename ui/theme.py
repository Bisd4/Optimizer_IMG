"""
ui/theme.py – Design tokens and style constants.
"""

# ── Colour palette ────────────────────────────────────────────────────────────
BG_PRIMARY      = "#0D0F1A"   # deepest background
BG_SECONDARY    = "#131625"   # card / panel background
BG_SURFACE      = "#1A1E33"   # elevated surface
BG_HOVER        = "#202440"   # hover state

ACCENT_PRIMARY  = "#6C63FF"   # violet
ACCENT_SECONDARY= "#A78BFA"   # lavender
ACCENT_SUCCESS  = "#10B981"   # emerald
ACCENT_ERROR    = "#F43F5E"   # rose
ACCENT_WARNING  = "#F59E0B"   # amber

TEXT_PRIMARY    = "#F1F5F9"   # almost white
TEXT_SECONDARY  = "#94A3B8"   # slate
TEXT_MUTED      = "#475569"   # muted slate

BORDER_DEFAULT  = "#2D3154"
BORDER_FOCUS    = "#6C63FF"

# ── Typography ────────────────────────────────────────────────────────────────
FONT_FAMILY     = "Segoe UI"
FONT_TITLE      = (FONT_FAMILY, 22, "bold")
FONT_SUBTITLE   = (FONT_FAMILY, 13, "normal")
FONT_LABEL      = (FONT_FAMILY, 11, "normal")
FONT_LABEL_BOLD = (FONT_FAMILY, 11, "bold")
FONT_SMALL      = (FONT_FAMILY, 9, "normal")
FONT_MONO       = ("Consolas", 10, "normal")

# ── Spacing ───────────────────────────────────────────────────────────────────
PAD_XL  = 32
PAD_LG  = 20
PAD_MD  = 12
PAD_SM  = 8
PAD_XS  = 4

# ── Radii ─────────────────────────────────────────────────────────────────────
RADIUS_LG = 16
RADIUS_MD = 10
RADIUS_SM = 6

# ── Sizes ─────────────────────────────────────────────────────────────────────
THUMB_SIZE   = 72   # px – thumbnail in file list
WINDOW_W     = 980
WINDOW_H     = 720
SIDEBAR_W    = 300
