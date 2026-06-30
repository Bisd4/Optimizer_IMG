"""
ui/widgets.py – Reusable custom widgets for the WebP Converter.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from typing import Callable, Optional

from PIL import Image, ImageTk

from converter import open_as_pillow_image, is_raw

from ui.theme import (
    BG_SECONDARY, BG_SURFACE, BG_HOVER, BG_PRIMARY,
    ACCENT_PRIMARY, ACCENT_SECONDARY, ACCENT_SUCCESS, ACCENT_ERROR, ACCENT_WARNING,
    TEXT_PRIMARY, TEXT_SECONDARY, TEXT_MUTED,
    BORDER_DEFAULT, BORDER_FOCUS,
    FONT_FAMILY, FONT_LABEL, FONT_LABEL_BOLD, FONT_SMALL, FONT_MONO,
    PAD_MD, PAD_SM, PAD_XS,
    THUMB_SIZE, RADIUS_SM,
)


# ── Animated Progress Bar ─────────────────────────────────────────────────────

class ProgressBar(tk.Canvas):
    """Custom animated progress bar with gradient fill."""

    HEIGHT = 10
    RADIUS = 5

    def __init__(self, master: tk.Widget, **kwargs):
        super().__init__(
            master,
            height=self.HEIGHT,
            bg=BG_SECONDARY,
            highlightthickness=0,
            **kwargs,
        )
        self._value: float = 0.0   # 0.0 – 1.0
        self._anim_value: float = 0.0
        self._after_id: Optional[str] = None
        self.bind("<Configure>", lambda _: self._draw())

    def set(self, value: float) -> None:
        """Set progress (0.0 – 1.0)."""
        self._value = max(0.0, min(1.0, value))
        self._animate()

    def _animate(self) -> None:
        if self._after_id:
            self.after_cancel(self._after_id)
        diff = self._value - self._anim_value
        if abs(diff) < 0.002:
            self._anim_value = self._value
            self._draw()
            return
        self._anim_value += diff * 0.15
        self._draw()
        self._after_id = self.after(16, self._animate)

    def _draw(self) -> None:
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 2:
            return
        self.delete("all")

        # Background track
        self._rounded_rect(0, 0, w, h, self.RADIUS, fill=BG_SURFACE, outline="")

        # Filled portion
        fill_w = max(self.RADIUS * 2, int(w * self._anim_value))
        if fill_w > 0:
            self._rounded_rect(0, 0, fill_w, h, self.RADIUS, fill=ACCENT_PRIMARY, outline="")

        # Shimmer effect on active bar
        if 0 < self._anim_value < 1.0 and fill_w > 20:
            x_shimmer = max(self.RADIUS, fill_w - 30)
            self._rounded_rect(x_shimmer, 2, fill_w - 2, h - 2, self.RADIUS - 1,
                               fill=ACCENT_SECONDARY, outline="")

    def _rounded_rect(self, x1, y1, x2, y2, r, **kw):
        self.create_polygon(
            x1 + r, y1,
            x2 - r, y1,
            x2, y1,
            x2, y1 + r,
            x2, y2 - r,
            x2, y2,
            x2 - r, y2,
            x1 + r, y2,
            x1, y2,
            x1, y2 - r,
            x1, y1 + r,
            x1, y1,
            smooth=True,
            **kw,
        )


# ── Quality Slider ────────────────────────────────────────────────────────────

class QualitySlider(tk.Frame):
    """A labelled quality slider with live value display."""

    def __init__(self, master: tk.Widget, **kwargs):
        super().__init__(master, bg=BG_SECONDARY, **kwargs)
        self._var = tk.IntVar(value=80)

        # Header row
        header = tk.Frame(self, bg=BG_SECONDARY)
        header.pack(fill="x", padx=PAD_MD, pady=(PAD_SM, 0))

        tk.Label(
            header, text="Calidad de exportación",
            font=FONT_LABEL_BOLD, fg=TEXT_PRIMARY, bg=BG_SECONDARY,
        ).pack(side="left")

        self._val_label = tk.Label(
            header, textvariable=self._var,
            font=(*FONT_LABEL_BOLD[:2], "bold"),
            fg=ACCENT_SECONDARY, bg=BG_SECONDARY,
        )
        self._val_label.pack(side="right")

        # Slider
        self._slider = tk.Scale(
            self,
            from_=1, to=100,
            orient="horizontal",
            variable=self._var,
            command=self._on_change,
            showvalue=False,
            bg=BG_SECONDARY,
            fg=TEXT_PRIMARY,
            troughcolor=BG_SURFACE,
            activebackground=ACCENT_PRIMARY,
            highlightthickness=0,
            sliderlength=22,
            bd=0,
        )
        # Style the slider thumb colour
        self._slider.configure(foreground=ACCENT_PRIMARY)
        self._slider.pack(fill="x", padx=PAD_MD, pady=(PAD_XS, 0))

        # Hint labels
        hint = tk.Frame(self, bg=BG_SECONDARY)
        hint.pack(fill="x", padx=PAD_MD, pady=(0, PAD_SM))
        tk.Label(hint, text="Máx. compresión", font=FONT_SMALL,
                 fg=TEXT_MUTED, bg=BG_SECONDARY).pack(side="left")
        tk.Label(hint, text="Máx. calidad", font=FONT_SMALL,
                 fg=TEXT_MUTED, bg=BG_SECONDARY).pack(side="right")

        # Description label
        self._desc = tk.Label(
            self, text="", font=FONT_SMALL,
            fg=ACCENT_WARNING, bg=BG_SECONDARY,
        )
        self._desc.pack(pady=(0, PAD_SM))
        self._on_change(80)

    def _on_change(self, val) -> None:
        v = int(val)
        if v <= 30:
            desc = "⚡ Ultra comprimido – archivos muy livianos"
            color = ACCENT_ERROR
        elif v <= 55:
            desc = "📦 Compresión agresiva – buen balance"
            color = ACCENT_WARNING
        elif v <= 75:
            desc = "⚖️  Balance óptimo – recomendado para web"
            color = ACCENT_SUCCESS
        elif v <= 90:
            desc = "🎨 Alta calidad – archivos un poco más grandes"
            color = ACCENT_SECONDARY
        else:
            desc = "💎 Calidad máxima – casi sin pérdida"
            color = TEXT_PRIMARY
        self._desc.configure(text=desc, fg=color)

    @property
    def value(self) -> int:
        return self._var.get()


# ── File Card ─────────────────────────────────────────────────────────────────

class FileCard(tk.Frame):
    """A card displaying a single file with thumbnail, name, size, and status."""

    STATUS_COLORS = {
        "pending":  TEXT_MUTED,
        "ok":       ACCENT_SUCCESS,
        "error":    ACCENT_ERROR,
        "skipped":  ACCENT_WARNING,
    }

    def __init__(self, master: tk.Widget, path: Path, on_delete: Optional[Callable[[Path], None]] = None, **kwargs):
        super().__init__(master, bg=BG_SURFACE, **kwargs)
        self.path = path
        self.on_delete = on_delete
        self._photo: Optional[ImageTk.PhotoImage] = None

        self._build(path)

    def _build(self, path: Path) -> None:
        # Thumbnail
        thumb_frame = tk.Frame(self, bg=BG_SURFACE, width=THUMB_SIZE, height=THUMB_SIZE)
        thumb_frame.pack(side="left", padx=PAD_SM, pady=PAD_SM)
        thumb_frame.pack_propagate(False)

        try:
            # Use the unified opener: works for RAW and standard formats
            img = open_as_pillow_image(path)
            img.thumbnail((THUMB_SIZE, THUMB_SIZE))
            self._photo = ImageTk.PhotoImage(img)
            img.close()
            lbl = tk.Label(thumb_frame, image=self._photo, bg=BG_SURFACE)
        except Exception:
            # Fallback icon (e.g. rawpy or pillow-heif not installed yet)
            lbl = tk.Label(thumb_frame, text="📷" if (is_raw(path) or path.suffix.lower() in (".heic", ".heif")) else "🖼",
                           font=(FONT_FAMILY, 24), fg=TEXT_MUTED, bg=BG_SURFACE)
        lbl.place(relx=0.5, rely=0.5, anchor="center")

        # Action column (Delete button)
        action_frame = tk.Frame(self, bg=BG_SURFACE)
        action_frame.pack(side="right", fill="y", padx=PAD_SM, pady=PAD_SM)

        if self.on_delete:
            del_btn = tk.Button(
                action_frame, text="✕", font=FONT_LABEL_BOLD,
                fg=TEXT_MUTED, bg=BG_SURFACE,
                activeforeground=ACCENT_ERROR, activebackground=BG_HOVER,
                relief="flat", bd=0, cursor="hand2",
                command=lambda: self.on_delete(self.path)  # type: ignore
            )
            del_btn.bind("<Enter>", lambda e: e.widget.configure(bg=BG_HOVER, fg=ACCENT_ERROR))
            del_btn.bind("<Leave>", lambda e: e.widget.configure(bg=BG_SURFACE, fg=TEXT_MUTED))
            del_btn.pack(side="top", anchor="ne")

        # Info column
        info = tk.Frame(self, bg=BG_SURFACE)
        info.pack(side="left", fill="both", expand=True, pady=PAD_SM)

        self._name_lbl = tk.Label(
            info, text=self._truncate(path.name, 28),
            font=FONT_LABEL_BOLD, fg=TEXT_PRIMARY, bg=BG_SURFACE, anchor="w",
        )
        self._name_lbl.pack(fill="x")

        size = path.stat().st_size
        self._size_lbl = tk.Label(
            info, text=self._fmt_size(size),
            font=FONT_SMALL, fg=TEXT_SECONDARY, bg=BG_SURFACE, anchor="w",
        )
        self._size_lbl.pack(fill="x")

        # Format badge (RAW / HEIF files get a special label)
        suffix = path.suffix.lower()
        if is_raw(path) or suffix in (".heic", ".heif"):
            is_heic = suffix in (".heic", ".heif")
            badge_text = f"HEIF  {path.suffix.upper()}" if is_heic else f"RAW  {path.suffix.upper()}"
            badge_color = ACCENT_SECONDARY if is_heic else ACCENT_WARNING
            raw_badge = tk.Label(
                info,
                text=badge_text,
                font=FONT_SMALL,
                fg=badge_color,
                bg=BG_SURFACE,
                anchor="w",
            )
            raw_badge.pack(fill="x")

        self._status_lbl = tk.Label(
            info, text="En espera…",
            font=FONT_SMALL, fg=TEXT_MUTED, bg=BG_SURFACE, anchor="w",
        )
        self._status_lbl.pack(fill="x", pady=(PAD_XS, 0))

    def update_status(self, status: str, detail: str = "") -> None:
        color = self.STATUS_COLORS.get(status, TEXT_MUTED)
        self._status_lbl.configure(text=detail, fg=color)

    @staticmethod
    def _truncate(text: str, max_len: int) -> str:
        return text if len(text) <= max_len else text[: max_len - 3] + "…"

    @staticmethod
    def _fmt_size(b: int) -> str:
        for unit in ("B", "KB", "MB", "GB"):
            if b < 1024:
                return f"{b:.0f} {unit}"
            b /= 1024  # type: ignore[assignment]
        return f"{b:.1f} GB"


# ── Stats Panel ───────────────────────────────────────────────────────────────

class StatsPanel(tk.Frame):
    """Displays conversion statistics in a grid."""

    def __init__(self, master: tk.Widget, **kwargs):
        super().__init__(master, bg=BG_SECONDARY, **kwargs)
        self._cells: dict[str, tk.Label] = {}
        self._build()

    def _build(self) -> None:
        items = [
            ("files",    "Archivos",        "0"),
            ("original", "Tamaño original", "—"),
            ("output",   "Tamaño final",    "—"),
            ("saved",    "Ahorro",          "—"),
        ]

        for col, (key, label_txt, default) in enumerate(items):
            cell = tk.Frame(self, bg=BG_SURFACE, padx=PAD_MD, pady=PAD_SM)
            cell.grid(row=0, column=col, padx=PAD_SM, pady=PAD_SM, sticky="nsew")
            self.columnconfigure(col, weight=1)

            val_lbl = tk.Label(
                cell, text=default,
                font=(FONT_FAMILY, 18, "bold"),
                fg=ACCENT_SECONDARY, bg=BG_SURFACE,
            )
            val_lbl.pack()

            tk.Label(
                cell, text=label_txt,
                font=FONT_SMALL, fg=TEXT_MUTED, bg=BG_SURFACE,
            ).pack()

            self._cells[key] = val_lbl

    def update(
        self,
        files: int = 0,
        original_bytes: int = 0,
        output_bytes: int = 0,
    ) -> None:
        saved = max(0, original_bytes - output_bytes)
        pct = (saved / original_bytes * 100) if original_bytes else 0

        self._cells["files"].configure(text=str(files))
        self._cells["original"].configure(text=self._fmt(original_bytes))
        self._cells["output"].configure(text=self._fmt(output_bytes))

        saved_txt = f"{self._fmt(saved)} ({pct:.1f}%)"
        color = ACCENT_SUCCESS if pct >= 10 else ACCENT_WARNING if pct > 0 else TEXT_MUTED
        self._cells["saved"].configure(text=saved_txt, fg=color)

    @staticmethod
    def _fmt(b: int) -> str:
        for unit in ("B", "KB", "MB", "GB"):
            if b < 1024:
                return f"{b:.1f} {unit}"
            b /= 1024  # type: ignore[assignment]
        return f"{b:.1f} GB"
