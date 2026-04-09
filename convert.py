#!/usr/bin/env python3
"""noise-recolor: Detect colors in an image and remap each with custom color + opacity."""

import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox
from pathlib import Path

import numpy as np
from PIL import Image


# ---------------------------------------------------------------------------
# Core logic
# ---------------------------------------------------------------------------

def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{r:02X}{g:02X}{b:02X}"


def detect_colors(path: str, n_colors: int) -> tuple[np.ndarray, list]:
    """
    Quantize image to n_colors using median-cut.
    Returns (quantized_arr, colors) where:
      quantized_arr: (h, w) int array, values 0..n-1
      colors: list of (label_idx, (r, g, b)) sorted by pixel count desc
    """
    img = Image.open(path).convert("RGB")
    quantized = img.quantize(colors=n_colors, method=Image.Quantize.MEDIANCUT)
    palette = quantized.getpalette()
    q_arr = np.array(quantized, dtype=np.int32)

    counts = np.bincount(q_arr.ravel(), minlength=n_colors)
    colors = []
    for idx in range(n_colors):
        if counts[idx] > 0:
            r, g, b = palette[idx * 3], palette[idx * 3 + 1], palette[idx * 3 + 2]
            colors.append((idx, (r, g, b)))

    colors.sort(key=lambda x: counts[x[0]], reverse=True)
    return q_arr, colors


def remap(q_arr: np.ndarray, palette_rows: list, output_path: str) -> None:
    """
    palette_rows: list of dicts with keys: idx, color_var, opacity_var
    """
    h, w = q_arr.shape
    out = np.zeros((h, w, 4), dtype=np.uint8)
    for row in palette_rows:
        idx = row["idx"]
        r, g, b = hex_to_rgb(row["color_var"].get())
        a = int(round(row["opacity_var"].get() * 255))
        out[q_arr == idx] = [r, g, b, a]
    Image.fromarray(out, "RGBA").save(output_path)


# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------

BG       = "#1e1e1e"
BG2      = "#2a2a2a"
BG3      = "#333333"
FG       = "#cccccc"
FG_DIM   = "#666666"
ACCENT   = "#0078d4"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("noise-recolor")
        self.resizable(True, True)
        self.configure(bg=BG)
        self.minsize(520, 200)

        self._q_arr: np.ndarray | None = None
        self._palette_rows: list[dict] = []

        self._build_ui()

    # ------------------------------------------------------------------
    # Widget helpers
    # ------------------------------------------------------------------

    def _label(self, parent, text, **kw):
        kw.setdefault("font", ("Helvetica", 11))
        kw.setdefault("fg", FG)
        kw.setdefault("bg", BG)
        return tk.Label(parent, text=text, **kw)

    def _button(self, parent, text, command, **kw):
        kw.setdefault("bg", BG3)
        kw.setdefault("fg", "#111111")
        kw.setdefault("relief", "flat")
        kw.setdefault("padx", 10)
        kw.setdefault("pady", 3)
        kw.setdefault("font", ("Helvetica", 10))
        return tk.Button(parent, text=text, command=command, **kw)

    # ------------------------------------------------------------------
    # UI build
    # ------------------------------------------------------------------

    def _build_ui(self):
        outer = tk.Frame(self, bg=BG, padx=20, pady=16)
        outer.pack(fill="both", expand=True)

        # --- Input row ---
        self._label(outer, "INPUT", font=("Helvetica", 9, "bold"),
                    fg=FG_DIM).pack(anchor="w", pady=(0, 4))
        file_row = tk.Frame(outer, bg=BG)
        file_row.pack(fill="x", pady=(0, 12))
        self._input_var = tk.StringVar()
        tk.Entry(file_row, textvariable=self._input_var, width=36,
                 bg=BG2, fg="#eeeeee", insertbackground="white",
                 relief="flat", font=("Helvetica", 10)).pack(side="left", padx=(0, 6))
        self._button(file_row, "Browse", self._browse).pack(side="left")

        # --- Detect row ---
        detect_row = tk.Frame(outer, bg=BG)
        detect_row.pack(fill="x", pady=(0, 12))
        self._label(detect_row, "Colors:").pack(side="left")
        self._n_colors_var = tk.IntVar(value=8)
        tk.Spinbox(detect_row, from_=2, to=32, textvariable=self._n_colors_var,
                   width=4, bg=BG2, fg="#eeeeee", insertbackground="white",
                   buttonbackground=BG3, relief="flat",
                   font=("Helvetica", 10)).pack(side="left", padx=6)
        self._button(detect_row, "Detect Colors", self._detect,
                     bg=ACCENT, fg="#111111",
                     font=("Helvetica", 10, "bold")).pack(side="left", padx=(8, 0))

        # --- Scrollable palette area ---
        self._label(outer, "PALETTE", font=("Helvetica", 9, "bold"),
                    fg=FG_DIM).pack(anchor="w", pady=(0, 4))

        palette_container = tk.Frame(outer, bg=BG)
        palette_container.pack(fill="both", expand=True, pady=(0, 12))

        self._canvas = tk.Canvas(palette_container, bg=BG2, highlightthickness=0,
                                 height=240)
        scrollbar = tk.Scrollbar(palette_container, orient="vertical",
                                 command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)

        self._palette_frame = tk.Frame(self._canvas, bg=BG2)
        self._canvas_window = self._canvas.create_window(
            (0, 0), window=self._palette_frame, anchor="nw")

        self._palette_frame.bind("<Configure>", self._on_palette_resize)
        self._canvas.bind("<Configure>", self._on_canvas_resize)

        # Placeholder text
        self._placeholder = self._label(
            self._palette_frame,
            "Browse an image and click Detect Colors",
            bg=BG2, fg=FG_DIM, font=("Helvetica", 10))
        self._placeholder.pack(pady=20)

        # --- Divider ---
        tk.Frame(outer, height=1, bg=BG3).pack(fill="x", pady=(0, 12))

        # --- Export ---
        self._button(outer, "Export PNG", self._export,
                     bg=ACCENT, fg="#111111",
                     font=("Helvetica", 11, "bold"),
                     padx=12, pady=6).pack(fill="x")

        # --- Status ---
        self._status_var = tk.StringVar(value="Ready")
        self._label(outer, "", textvariable=self._status_var,
                    font=("Helvetica", 9), fg=FG_DIM).pack(pady=(8, 0))

    def _on_palette_resize(self, _event):
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _on_canvas_resize(self, event):
        self._canvas.itemconfig(self._canvas_window, width=event.width)

    # ------------------------------------------------------------------
    # Palette row builder
    # ------------------------------------------------------------------

    def _build_palette_rows(self, colors: list):
        """Rebuild palette area with one row per detected color."""
        for w in self._palette_frame.winfo_children():
            w.destroy()
        self._palette_rows.clear()

        for label_idx, (r, g, b) in colors:
            orig_hex = rgb_to_hex(r, g, b)
            self._add_palette_row(label_idx, orig_hex)

        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _add_palette_row(self, label_idx: int, orig_hex: str):
        row = tk.Frame(self._palette_frame, bg=BG2, pady=6, padx=10)
        row.pack(fill="x", pady=1)

        # Original color swatch
        tk.Label(row, bg=orig_hex, width=3, relief="flat").pack(side="left")
        self._label(row, "  →  ", bg=BG2, fg=FG_DIM,
                    font=("Helvetica", 12)).pack(side="left")

        # New color controls
        color_var = tk.StringVar(value=orig_hex)
        new_swatch = tk.Label(row, bg=orig_hex, width=3, relief="flat")
        new_swatch.pack(side="left", padx=(0, 4))

        entry = tk.Entry(row, textvariable=color_var, width=9,
                         bg=BG3, fg="#eeeeee", insertbackground="white",
                         relief="flat", font=("Helvetica", 10))
        entry.pack(side="left", padx=(0, 4))

        def pick(cv=color_var, sw=new_swatch):
            result = colorchooser.askcolor(color=cv.get(), title="Choose replacement color")
            if result and result[1]:
                cv.set(result[1].upper())
                sw.config(bg=result[1].upper())

        tk.Button(row, text="Pick", command=pick,
                  bg=BG3, fg="#111111", relief="flat",
                  padx=6, pady=1,
                  font=("Helvetica", 9)).pack(side="left", padx=(0, 8))

        def on_typed(*_, cv=color_var, sw=new_swatch):
            val = cv.get().strip()
            if not val.startswith("#"):
                val = "#" + val
            try:
                self.winfo_rgb(val)
                sw.config(bg=val)
            except tk.TclError:
                pass
        color_var.trace_add("write", on_typed)

        # Opacity slider
        opacity_var = tk.DoubleVar(value=1.0)
        tk.Scale(row, from_=0.0, to=1.0, resolution=0.01,
                 orient="horizontal", variable=opacity_var,
                 length=120, bg=BG2, fg=FG,
                 troughcolor=BG3, highlightthickness=0,
                 sliderrelief="flat", showvalue=False).pack(side="left")
        op_lbl = self._label(row, "1.00", bg=BG2, font=("Helvetica", 9))
        op_lbl.pack(side="left", padx=(4, 0))
        opacity_var.trace_add("write",
            lambda *_, v=opacity_var, l=op_lbl: l.config(text=f"{v.get():.2f}"))

        self._palette_rows.append({
            "idx": label_idx,
            "color_var": color_var,
            "opacity_var": opacity_var,
        })

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def _browse(self):
        path = filedialog.askopenfilename(
            title="Select image",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.bmp"),
                       ("All files", "*")],
        )
        if path:
            self._input_var.set(path)

    def _detect(self):
        path = self._input_var.get().strip()
        if not path:
            messagebox.showwarning("No file", "Choose an input image first.")
            return
        if not Path(path).exists():
            messagebox.showerror("File not found", f"Cannot find:\n{path}")
            return

        n = self._n_colors_var.get()
        self._status_var.set(f"Detecting {n} colors…")
        self.update_idletasks()
        try:
            self._q_arr, colors = detect_colors(path, n)
            self._build_palette_rows(colors)
            self._status_var.set(f"Found {len(colors)} colors — adjust and export")
        except Exception as exc:
            messagebox.showerror("Detection failed", str(exc))
            self._status_var.set("Error — see dialog")

    def _export(self):
        if self._q_arr is None or not self._palette_rows:
            messagebox.showwarning("No palette", "Detect colors first.")
            return

        input_path = self._input_var.get().strip()
        output_path = filedialog.asksaveasfilename(
            title="Save PNG as",
            defaultextension=".png",
            filetypes=[("PNG files", "*.png")],
            initialfile=Path(input_path).stem + "_recolored.png",
        )
        if not output_path:
            return

        self._status_var.set("Exporting…")
        self.update_idletasks()
        try:
            remap(self._q_arr, self._palette_rows, output_path)
            self._status_var.set(f"Saved → {Path(output_path).name}")
        except Exception as exc:
            messagebox.showerror("Export failed", str(exc))
            self._status_var.set("Error — see dialog")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app = App()
    app.mainloop()
