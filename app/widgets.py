"""Reusable Tkinter widgets: scrolling, hover tooltips and table hover text."""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont, ttk
from typing import Dict, Optional, Tuple

from app.theme import BG, PANEL_ALT, TEXT


def _popup(parent: tk.Widget, text: str, x: int, y: int, wraplength: int) -> tk.Toplevel:
    """Create a borderless text popup at screen position (x, y)."""
    window = tk.Toplevel(parent)
    window.wm_overrideredirect(True)
    window.wm_geometry(f"+{x}+{y}")
    tk.Label(
        window, text=text, justify="left", wraplength=wraplength,
        background=PANEL_ALT, foreground=TEXT, relief="solid", borderwidth=1, padx=10, pady=8,
    ).pack()
    return window


class TreeHover:
    """Show the full text of a truncated table cell or heading on hover."""

    def __init__(self, tree: ttk.Treeview, headings: Dict[str, str]) -> None:
        self.tree = tree
        self.headings = headings
        self.heading_help: Dict[str, str] = {}
        self.cell_help: Dict[Tuple[str, str], str] = {}
        self.window: Optional[tk.Toplevel] = None
        self.current: Optional[Tuple[str, str]] = None
        tree.bind("<Motion>", self._on_motion, add="+")
        tree.bind("<Leave>", lambda _: self._hide(), add="+")

    def _on_motion(self, event: tk.Event) -> None:
        region = self.tree.identify_region(event.x, event.y)
        column_id = self.tree.identify_column(event.x)
        if region not in ("heading", "cell") or not column_id:
            self._hide()
            return
        key = self.tree["columns"][int(column_id[1:]) - 1]
        width = int(self.tree.column(key, "width"))
        if region == "heading":
            shown = str(self.tree.heading(key, "text"))
            text = self.heading_help.get(key) or (self.headings[key] if "\u2026" in shown else "")
            target = ("heading", key)
        else:
            item = self.tree.identify_row(event.y)
            text = str(self.tree.set(item, key)) if item else ""
            cell_font = tkfont.nametofont("TkDefaultFont")
            text = text if cell_font.measure(text) > width - 12 else ""
            text = self.cell_help.get((item, key), text) if item else text
            target = (item, key)
        if not text:
            self._hide()
        elif target != self.current:
            self._hide()
            self.current = target
            self._show(text, event.x_root, event.y_root)

    def _show(self, text: str, x: int, y: int) -> None:
        self.window = _popup(self.tree, text, x + 12, y + 16, 420)

    def _hide(self) -> None:
        self.current = None
        if self.window is not None:
            self.window.destroy()
            self.window = None


class ScrollableFrame(ttk.Frame):
    """A ttk frame with a vertical scrollbar for laptop-sized screens."""

    def __init__(self, parent: tk.Widget) -> None:
        super().__init__(parent)
        self.canvas = tk.Canvas(self, background=BG, highlightthickness=0, bd=0)
        self.scrollbar = ttk.Scrollbar(
            self, orient="vertical", command=self.canvas.yview
        )
        self.inner = ttk.Frame(self.canvas)
        self.inner.bind(
            "<Configure>",
            lambda _: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self._window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.bind_all(sequence, self._on_mousewheel, add="+")

    def _on_mousewheel(self, event: tk.Event) -> None:
        widget = self.winfo_containing(event.x_root, event.y_root)
        if widget is None or not str(widget).startswith(str(self)):
            return
        if widget.winfo_class() == "TCombobox":
            return
        first, last = self.canvas.yview()
        if first <= 0.0 and last >= 1.0:
            return
        if event.num == 4:
            steps = -1
        elif event.num == 5:
            steps = 1
        else:
            steps = -1 if event.delta > 0 else 1
        self.canvas.yview_scroll(steps * 3, "units")

    def _on_canvas_configure(self, event: tk.Event) -> None:
        self.canvas.itemconfigure(self._window, width=event.width)
        self.event_generate("<<CanvasResized>>")


class Tooltip:
    """Hover tooltip shown beneath a widget."""

    def __init__(self, widget: tk.Widget, text: str, wraplength: int = 440, side: str = "below") -> None:
        self.widget = widget
        self.side = side
        self.text = text
        self.wraplength = wraplength
        self.window: Optional[tk.Toplevel] = None
        widget.bind("<Enter>", self._show, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<Destroy>", self._hide, add="+")

    def _show(self, _event: Optional[tk.Event] = None) -> None:
        if self.window is not None:
            return
        if self.side == "right":
            x = self.widget.winfo_rootx() + self.widget.winfo_width() + 8
            y = self.widget.winfo_rooty()
        else:
            x = self.widget.winfo_rootx()
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.window = _popup(self.widget, self.text, x, y, self.wraplength)

    def _hide(self, _event: Optional[tk.Event] = None) -> None:
        if self.window is not None:
            self.window.destroy()
            self.window = None
