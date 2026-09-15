"""
ui/app.py – Main application window for WebP Converter.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import List, Optional
import tkinter as tk

from converter import convert_batch, SUPPORTED_FORMATS, RAW_FORMATS, _RAW_EXTS, SIZE_PRESETS, ConversionStats, is_raw, open_as_pillow_image
from ui.theme import (
    BG_PRIMARY, BG_SECONDARY, BG_SURFACE, BG_HOVER,
    ACCENT_PRIMARY, ACCENT_SECONDARY, ACCENT_SUCCESS, ACCENT_ERROR, ACCENT_WARNING,
    TEXT_PRIMARY, TEXT_SECONDARY, TEXT_MUTED,
    BORDER_DEFAULT,
    FONT_TITLE, FONT_SUBTITLE, FONT_LABEL, FONT_LABEL_BOLD, FONT_SMALL,
    PAD_XL, PAD_LG, PAD_MD, PAD_SM, PAD_XS,
    WINDOW_W, WINDOW_H, SIDEBAR_W,
)
from ui.widgets import ProgressBar, QualitySlider, FileCard


# ── Helper: rounded button ────────────────────────────────────────────────────

def _btn(master, text, command, fg=TEXT_PRIMARY, bg=ACCENT_PRIMARY,
         active_bg=ACCENT_SECONDARY, font=FONT_LABEL_BOLD, padx=PAD_LG, pady=PAD_SM,
         cursor="hand2"):
    b = tk.Button(
        master, text=text, command=command,
        font=font, fg=fg, bg=bg, activebackground=active_bg, activeforeground=fg,
        relief="flat", bd=0, padx=padx, pady=pady, cursor=cursor,
    )
    b.bind("<Enter>", lambda _: b.configure(bg=active_bg))
    b.bind("<Leave>", lambda _: b.configure(bg=bg))
    return b


# ── Main App ──────────────────────────────────────────────────────────────────

class WebPConverterApp(tk.Tk):
    """Main application window."""

    def __init__(self):
        super().__init__()
        self.title("WebP Converter — Optimizador de Imágenes")
        self.geometry(f"{WINDOW_W}x{WINDOW_H}")
        self.minsize(820, 600)
        self.configure(bg=BG_PRIMARY)
        self._center_window()

        # Try to set an icon
        try:
            icon_path = Path(__file__).parent.parent / "assets" / "icon.ico"
            if icon_path.exists():
                self.iconbitmap(str(icon_path))
        except Exception:
            pass

        # State
        self._files: List[Path] = []
        self._output_dir: Optional[Path] = None
        self._converting = False
        self._cancel_requested = False
        self._card_map: dict[Path, FileCard] = {}
        self._size_var = tk.StringVar(value="< 1 MB")
        self._eta_seconds = 0.0
        self._timer_id: Optional[str] = None

        self._build_ui()

    # ── Layout ────────────────────────────────────────────────────────────────

    def _build_ui(self):
        # ── Header bar ───────────────────────────────────────────────────────
        header = tk.Frame(self, bg=BG_SECONDARY, height=64)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        left_h = tk.Frame(header, bg=BG_SECONDARY)
        left_h.pack(side="left", padx=PAD_XL, pady=PAD_MD)

        tk.Label(
            left_h, text="⚡Pesadilla Optimizer",
            font=FONT_TITLE, fg=TEXT_PRIMARY, bg=BG_SECONDARY,
        ).pack(side="left", padx=(0, PAD_SM))

        tk.Label(
            left_h, text="NolbertoCS",
            font=FONT_SUBTITLE, fg=TEXT_MUTED, bg=BG_SECONDARY,
        ).pack(side="left", pady=(4, 0))

        # Badge
        badge = tk.Label(
            header, text="PNG · JPG · JPEG · HEIC · HEIF · TIF · BMP · CR2 · NEF · ARW · RAF · ORF · RW2 · DNG → WebP",
            font=FONT_SMALL, fg=ACCENT_SECONDARY,
            bg=BG_SURFACE, padx=PAD_SM, pady=PAD_XS,
        )
        badge.pack(side="right", padx=PAD_XL)

        # Separator
        tk.Frame(self, bg=BORDER_DEFAULT, height=1).pack(fill="x")

        # ── Body ─────────────────────────────────────────────────────────────
        body = tk.Frame(self, bg=BG_PRIMARY)
        body.pack(fill="both", expand=True)

        # Sidebar (right)
        sidebar = tk.Frame(body, bg=BG_SECONDARY, width=SIDEBAR_W)
        sidebar.pack(side="right", fill="y")
        sidebar.pack_propagate(False)

        self._build_sidebar(sidebar)

        # Main area (left)
        main = tk.Frame(body, bg=BG_PRIMARY)
        main.pack(side="left", fill="both", expand=True)

        self._build_main(main)

    def _build_sidebar(self, parent: tk.Frame):
        tk.Frame(parent, bg=BORDER_DEFAULT, height=1).pack(fill="x")

        # Section: Output folder
        sec1 = tk.Frame(parent, bg=BG_SECONDARY)
        sec1.pack(fill="x", padx=PAD_MD, pady=(PAD_LG, 0))

        tk.Label(sec1, text="📁  Carpeta de salida", font=FONT_LABEL_BOLD,
                 fg=TEXT_PRIMARY, bg=BG_SECONDARY).pack(anchor="w")

        self._out_lbl = tk.Label(
            sec1, text="Sin seleccionar",
            font=FONT_SMALL, fg=TEXT_MUTED, bg=BG_SURFACE,
            padx=PAD_SM, pady=PAD_XS, anchor="w", wraplength=SIDEBAR_W - 40,
            justify="left",
        )
        self._out_lbl.pack(fill="x", pady=(PAD_XS, PAD_SM))

        _btn(sec1, "  Seleccionar carpeta", self._pick_output_dir,
             bg=BG_SURFACE, active_bg=BG_HOVER).pack(fill="x")

        tk.Frame(parent, bg=BORDER_DEFAULT, height=1).pack(fill="x", pady=PAD_MD, padx=PAD_MD)

        # Section: Quality slider
        self._quality_slider = QualitySlider(parent)
        self._quality_slider.pack(fill="x", padx=PAD_MD, pady=(0, PAD_SM))

        tk.Frame(parent, bg=BORDER_DEFAULT, height=1).pack(fill="x", padx=PAD_MD, pady=(PAD_SM, 0))

        # Section: Max output size ────────────────────────────────────────────
        sec_size = tk.Frame(parent, bg=BG_SECONDARY)
        sec_size.pack(fill="x", padx=PAD_MD, pady=(PAD_SM, PAD_SM))

        size_header = tk.Frame(sec_size, bg=BG_SECONDARY)
        size_header.pack(fill="x", pady=(0, PAD_XS))
        tk.Label(size_header, text="⚖️  Tamaño máximo de salida",
                 font=FONT_LABEL_BOLD, fg=TEXT_PRIMARY, bg=BG_SECONDARY).pack(side="left")

        # Pill-style preset buttons
        presets_frame = tk.Frame(sec_size, bg=BG_SECONDARY)
        presets_frame.pack(fill="x")

        self._size_buttons: dict[str, tk.Button] = {}
        for label in SIZE_PRESETS:
            btn = tk.Button(
                presets_frame, text=label,
                font=FONT_SMALL,
                relief="flat", bd=0,
                padx=PAD_SM, pady=PAD_XS,
                cursor="hand2",
                command=lambda l=label: self._select_size(l),
            )
            btn.pack(side="left", padx=(0, PAD_XS), pady=PAD_XS)
            self._size_buttons[label] = btn

        # Size hint
        self._size_hint = tk.Label(
            sec_size, text="",
            font=FONT_SMALL, fg=ACCENT_SUCCESS, bg=BG_SECONDARY, anchor="w",
        )
        self._size_hint.pack(fill="x", pady=(PAD_XS, 0))

        # Apply initial selection styling
        self._select_size("< 1 MB")

        tk.Frame(parent, bg=BORDER_DEFAULT, height=1).pack(fill="x", padx=PAD_MD, pady=(PAD_SM, 0))

        # Progress section
        prog_frame = tk.Frame(parent, bg=BG_SECONDARY)
        prog_frame.pack(fill="x", padx=PAD_MD, pady=(0, PAD_SM))

        prog_header = tk.Frame(prog_frame, bg=BG_SECONDARY)
        prog_header.pack(fill="x", pady=(0, PAD_XS))
        tk.Label(prog_header, text="Progreso", font=FONT_LABEL_BOLD,
                 fg=TEXT_PRIMARY, bg=BG_SECONDARY).pack(side="left")
        self._pct_lbl = tk.Label(prog_header, text="0%", font=FONT_LABEL_BOLD,
                                  fg=ACCENT_SECONDARY, bg=BG_SECONDARY)
        self._pct_lbl.pack(side="right")
        self._pct_lbl.pack(side="right")

        self._progress_bar = ProgressBar(parent)
        self._progress_bar.pack(fill="x", padx=PAD_MD, pady=(0, PAD_SM))

        # Status and ETA
        status_frame = tk.Frame(parent, bg=BG_SECONDARY)
        status_frame.pack(fill="x", padx=PAD_LG, pady=(0, PAD_MD))

        self._status_lbl = tk.Label(
            status_frame, text="Listo para convertir",
            font=FONT_SMALL, fg=TEXT_MUTED, bg=BG_SECONDARY, anchor="w",
        )
        self._status_lbl.pack(side="left")

        self._eta_lbl = tk.Label(
            status_frame, text="",
            font=FONT_SMALL, fg=ACCENT_WARNING, bg=BG_SECONDARY, anchor="e",
        )
        self._eta_lbl.pack(side="right")

        # Action buttons (pinned at bottom)
        btn_frame = tk.Frame(parent, bg=BG_SECONDARY)
        btn_frame.pack(side="bottom", fill="x", padx=PAD_MD, pady=PAD_MD)

        self._convert_btn = _btn(
            btn_frame, "  Convertir imágenes ▶", self._start_conversion,
            bg=ACCENT_PRIMARY, active_bg=ACCENT_SECONDARY,
            pady=PAD_MD,
        )
        self._convert_btn.pack(fill="x", pady=(0, PAD_SM))

        self._cancel_btn = _btn(
            btn_frame, "  Cancelar", self._cancel_conversion,
            bg=BG_SURFACE, active_bg=ACCENT_ERROR,
            pady=PAD_SM,
        )
        self._cancel_btn.pack(fill="x", pady=(0, PAD_SM))
        self._cancel_btn.configure(state="disabled", fg=TEXT_MUTED)

        _btn(btn_frame, "  Limpiar todo", self._clear_all,
             bg=BG_SURFACE, active_bg=BG_HOVER, pady=PAD_SM).pack(fill="x")

    def _build_main(self, parent: tk.Frame):
        # Drop zone / Add files area
        drop_zone = tk.Frame(
            parent, bg=BG_SURFACE,
            highlightbackground=BORDER_DEFAULT, highlightthickness=2,
        )
        drop_zone.pack(fill="x", padx=PAD_LG, pady=PAD_LG)

        inner = tk.Frame(drop_zone, bg=BG_SURFACE, pady=PAD_LG)
        inner.pack(fill="x")

        tk.Label(inner, text="🖼", font=("Segoe UI Emoji", 32),
                 fg=ACCENT_PRIMARY, bg=BG_SURFACE).pack()
        tk.Label(inner, text="Arrastra imágenes aquí o haz clic para seleccionar",
                 font=FONT_LABEL_BOLD, fg=TEXT_PRIMARY, bg=BG_SURFACE).pack(pady=(PAD_XS, 0))
        tk.Label(inner, text="Soporta PNG, JPG, JPEG, HEIC, HEIF, TIF, BMP, RAW (CR2, NEF, ARW…) y más — selección múltiple",
                 font=FONT_SMALL, fg=TEXT_MUTED, bg=BG_SURFACE).pack(pady=(PAD_XS, PAD_SM))

        btn_row = tk.Frame(inner, bg=BG_SURFACE)
        btn_row.pack()
        _btn(btn_row, " + Agregar imágenes", self._pick_files,
             bg=ACCENT_PRIMARY, active_bg=ACCENT_SECONDARY,
             pady=PAD_SM).pack(side="left", padx=PAD_SM)
        _btn(btn_row, " Agregar carpeta", self._pick_folder,
             bg=BG_SECONDARY, active_bg=BG_HOVER,
             pady=PAD_SM).pack(side="left", padx=PAD_SM)

        # Bind clicks on the whole drop zone
        for widget in (drop_zone, inner):
            widget.bind("<Button-1>", lambda _: self._pick_files())

        # File list header
        list_header = tk.Frame(parent, bg=BG_PRIMARY)
        list_header.pack(fill="x", padx=PAD_LG)

        self._files_count_lbl = tk.Label(
            list_header, text="Sin archivos cargados",
            font=FONT_LABEL_BOLD, fg=TEXT_SECONDARY, bg=BG_PRIMARY,
        )
        self._files_count_lbl.pack(side="left", pady=PAD_SM)

        # Scrollable file list
        list_outer = tk.Frame(parent, bg=BG_PRIMARY)
        list_outer.pack(fill="both", expand=True, padx=PAD_LG, pady=(0, PAD_MD))

        canvas = tk.Canvas(list_outer, bg=BG_PRIMARY, highlightthickness=0)
        scrollbar = tk.Scrollbar(list_outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        self._file_list_frame = tk.Frame(canvas, bg=BG_PRIMARY)
        canvas_window = canvas.create_window((0, 0), window=self._file_list_frame, anchor="nw")

        def _on_frame_configure(event):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def _on_canvas_configure(event):
            canvas.itemconfig(canvas_window, width=event.width)

        self._file_list_frame.bind("<Configure>", _on_frame_configure)
        canvas.bind("<Configure>", _on_canvas_configure)

        # Mouse wheel scrolling
        def _on_mouse_wheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        canvas.bind_all("<MouseWheel>", _on_mouse_wheel)

        self._canvas = canvas

    # ── File picking ──────────────────────────────────────────────────────────

    def _pick_files(self):
        # Build RAW extensions string for the dialog
        raw_exts = " ".join(
            f"*{ext} *{ext.upper()}" for ext in sorted(_RAW_EXTS)
        )
        raw_by_brand = [
            (brand, " ".join(f"*{e} *{e.upper()}" for e in exts))
            for brand, exts in RAW_FORMATS.items()
        ]

        filetypes = [
            ("Todas las imágenes soportadas",
             "*.png *.jpg *.jpeg *.tif *.tiff *.bmp *.gif *.heic *.heif " + raw_exts),
            ("Estándar web (PNG, JPG, JPEG, TIF, BMP)",
             "*.png *.jpg *.jpeg *.tif *.tiff *.bmp"),
        ]
        for brand, pattern in raw_by_brand:
            filetypes.append((f"RAW – {brand}", pattern))
        filetypes.append(("Todos los archivos", "*.*"))

        paths = filedialog.askopenfilenames(
            title="Seleccionar imágenes",
            filetypes=filetypes,
        )
        if paths:
            self._add_files([Path(p) for p in paths])

    def _pick_folder(self):
        folder = filedialog.askdirectory(title="Seleccionar carpeta de imágenes")
        if folder:
            folder_path = Path(folder)
            images = [
                f for f in folder_path.iterdir()
                if f.is_file() and f.suffix.lower() in SUPPORTED_FORMATS
            ]
            if images:
                self._add_files(images)
            else:
                messagebox.showinfo(
                    "Sin imágenes",
                    "La carpeta seleccionada no contiene imágenes soportadas (PNG, JPG, HEIC, RAW, etc.).",
                )

    def _pick_output_dir(self):
        folder = filedialog.askdirectory(title="Seleccionar carpeta de salida")
        if folder:
            self._output_dir = Path(folder)
            display = str(self._output_dir)
            if len(display) > 35:
                display = "…" + display[-33:]
            self._out_lbl.configure(text=display, fg=TEXT_PRIMARY)

    # ── Size selector ─────────────────────────────────────────────────────────

    def _select_size(self, label: str) -> None:
        """Update pill button styles and hint when user picks a size preset."""
        self._size_var.set(label)
        for lbl, btn in self._size_buttons.items():
            if lbl == label:
                btn.configure(bg=ACCENT_PRIMARY, fg=TEXT_PRIMARY,
                              activebackground=ACCENT_SECONDARY)
            else:
                btn.configure(bg=BG_SURFACE, fg=TEXT_SECONDARY,
                              activebackground=BG_HOVER)

        hints = {
            "< 300 KB":   "⚡ Ideal para thumbnails y miniaturas web",
            "< 500 KB":   "🚀 Óptimo para redes sociales y e-commerce",
            "< 1 MB":     "⚖️  Balance recomendado para la mayoría de sitios",
            "< 2 MB":     "🎨 Para portfolios y fotografía de alta calidad",
            "Sin límite": "💎 Sin restricción — se respeta la calidad del slider",
        }
        self._size_hint.configure(text=hints.get(label, ""))

    # ── File management ───────────────────────────────────────────────────────

    def _add_files(self, paths: List[Path]):
        new_paths = [
            p for p in paths
            if p.suffix.lower() in SUPPORTED_FORMATS and p not in self._files
        ]
        if not new_paths:
            return

        for path in new_paths:
            self._files.append(path)
            card = FileCard(self._file_list_frame, path, on_delete=self._remove_file)
            card.pack(fill="x", pady=(0, PAD_XS))
            self._card_map[path] = card

        self._update_files_count()

    def _remove_file(self, path: Path):
        if self._converting:
            messagebox.showwarning("Conversión en curso", "No puedes eliminar imágenes mientras se están convirtiendo.")
            return
        if path in self._files:
            self._files.remove(path)
        if path in self._card_map:
            card = self._card_map.pop(path)
            card.destroy()
        self._update_files_count()

    def _update_files_count(self):
        count = len(self._files)
        if count == 0:
            self._files_count_lbl.configure(text="Sin archivos cargados")
        else:
            self._files_count_lbl.configure(
                text=f"{count} imagen{'es' if count != 1 else ''} cargada{'s' if count != 1 else ''}"
            )

    def _clear_all(self):
        if self._converting:
            return
        if self._timer_id:
            self.after_cancel(self._timer_id)
            self._timer_id = None
        self._files.clear()
        self._card_map.clear()
        for widget in self._file_list_frame.winfo_children():
            widget.destroy()
        self._update_files_count()
        self._progress_bar.set(0)
        self._pct_lbl.configure(text="0%")
        self._eta_lbl.configure(text="")
        self._status_lbl.configure(text="Listo para convertir", fg=TEXT_MUTED)

    # ── Conversion ────────────────────────────────────────────────────────────

    def _start_conversion(self):
        if not self._files:
            messagebox.showwarning("Sin imágenes", "Agrega al menos una imagen antes de convertir.")
            return
        if not self._output_dir:
            messagebox.showwarning("Sin carpeta de salida", "Selecciona una carpeta de destino primero.")
            return
        if self._converting:
            return

        self._converting = True
        self._cancel_requested = False
        self._convert_btn.configure(state="disabled", bg=BG_SURFACE, fg=TEXT_MUTED)
        self._cancel_btn.configure(state="normal", bg=BG_SURFACE, fg=ACCENT_ERROR)
        self._status_lbl.configure(text="Convirtiendo…", fg=ACCENT_SECONDARY)
        self._start_time = time.time()
        
        # Calculate an initial ETA estimate (more pessimistic to avoid finishing too early)
        total_mb = sum(f.stat().st_size for f in self._files if f.exists()) / (1024 * 1024)
        self._eta_seconds = max(5.0, (len(self._files) * 1.0) + (total_mb * 0.4))
        
        self._tick_timer()

        quality = self._quality_slider.value
        max_size = SIZE_PRESETS[self._size_var.get()]

        thread = threading.Thread(
            target=self._run_conversion,
            args=(list(self._files), self._output_dir, quality, max_size),
            daemon=True,
        )
        thread.start()

    def _tick_timer(self):
        if not self._converting:
            return
        
        # Prevent hitting zero prematurely: if we drop to 2 seconds and aren't done, bump it up
        if self._eta_seconds <= 2.0 and self._pct_lbl.cget("text") != "100%":
            self._eta_seconds += 3.0
            
        r_mins, r_secs = divmod(int(self._eta_seconds), 60)
        self._eta_lbl.configure(text=f"⏱️ Restante: {r_mins:02d}:{r_secs:02d}")
        
        if self._eta_seconds > 0:
            self._eta_seconds = max(0.0, self._eta_seconds - 1)
            
        self._timer_id = self.after(1000, self._tick_timer)

    def _run_conversion(self, files: List[Path], output_dir: Path, quality: int, max_size: Optional[int]):
        orig_total = 0
        out_total = 0
        done = 0

        def progress(current, total_count, result):
            nonlocal done, orig_total, out_total
            done = current
            if result.success:
                orig_total += result.original_size
                out_total += result.converted_size
                card = self._card_map.get(result.source_path)
                if card:
                    savings = result.savings_percent
                    # Build a rich status line
                    parts = [f"✓ {self._fmt(result.converted_size)}  (–{savings:.1f}%)",
                             f"Q:{result.final_quality}"]
                    if result.was_resized:
                        ow, oh = result.original_dimensions
                        fw, fh = result.final_dimensions
                        parts.append(f"↓ {ow}×{oh} → {fw}×{fh}")
                    self.after(0, card.update_status, "ok", "   ".join(parts))
            else:
                card = self._card_map.get(result.source_path)
                if card:
                    self.after(0, card.update_status, "error", f"✗ Error: {result.error[:40]}")

            pct = current / total_count
            
            # Calculate ETA
            elapsed = time.time() - self._start_time
            if current > 0 and current < total_count:
                remaining_items = total_count - current
                new_eta = (elapsed / current) * remaining_items
                # Blend the new accurate ETA with the current countdown
                # (40% real speed, 60% previous estimation for smoothness)
                self._eta_seconds = (new_eta * 0.4) + (self._eta_seconds * 0.6)
            else:
                self._eta_seconds = 0.0

            self.after(0, self._progress_bar.set, pct)
            self.after(0, self._pct_lbl.configure, {"text": f"{int(pct * 100)}%"})
            self.after(
                0, self._status_lbl.configure,
                {"text": f"Procesando {current}/{total_count}…", "fg": ACCENT_SECONDARY},
            )

        stats = convert_batch(
            files,
            output_dir,
            quality=quality,
            max_size_bytes=max_size,
            progress_callback=progress,
            cancel_flag=lambda: self._cancel_requested,
        )

        self.after(0, self._on_conversion_done, stats)

    def _on_conversion_done(self, stats: ConversionStats):
        self._converting = False
        if self._timer_id:
            self.after_cancel(self._timer_id)
            self._timer_id = None
        
        self._convert_btn.configure(state="normal", bg=ACCENT_PRIMARY, fg=TEXT_PRIMARY)
        self._cancel_btn.configure(state="disabled", fg=TEXT_MUTED)

        if self._cancel_requested:
            self._status_lbl.configure(text="Conversión cancelada.", fg=ACCENT_ERROR)
            self._progress_bar.set(0)
            self._pct_lbl.configure(text="0%")
            self._eta_lbl.configure(text="")
            return

        self._progress_bar.set(1.0)
        self._pct_lbl.configure(text="100%")
        self._eta_lbl.configure(text="")

        ok = stats.successful
        fail = stats.failed
        pct = stats.total_savings_percent

        if fail == 0:
            msg = f"✅ {ok} imagen{'es' if ok != 1 else ''} convertida{'s' if ok != 1 else ''} con éxito."
            if pct > 0:
                msg += f"\n💾 Ahorro total: {pct:.1f}%"
            self._status_lbl.configure(text=f"Listo — {ok} archivos convertidos", fg=ACCENT_SUCCESS)
            messagebox.showinfo("¡Conversión completada!", msg)
        else:
            self._status_lbl.configure(
                text=f"Completado con {fail} error{'es' if fail != 1 else ''}",
                fg=ACCENT_ERROR,
            )
            messagebox.showwarning(
                "Conversión completada con errores",
                f"✅ Exitosos: {ok}\n❌ Fallidos: {fail}\n\nRevisa las tarjetas en rojo.",
            )

    def _cancel_conversion(self):
        self._cancel_requested = True
        self._status_lbl.configure(text="Cancelando…", fg=ACCENT_ERROR)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _center_window(self):
        self.update_idletasks()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw - WINDOW_W) // 2
        y = (sh - WINDOW_H) // 2
        self.geometry(f"{WINDOW_W}x{WINDOW_H}+{x}+{y}")

    @staticmethod
    def _fmt(b: int) -> str:
        for unit in ("B", "KB", "MB", "GB"):
            if b < 1024:
                return f"{b:.0f} {unit}"
            b /= 1024  # type: ignore[assignment]
        return f"{b:.1f} GB"
