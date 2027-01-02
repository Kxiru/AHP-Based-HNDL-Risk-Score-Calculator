"""Tkinter desktop interface for the AHP-Based HNDL Risk Score Calculator.

Mathematical and scoring logic lives in ``app.ahp``, ``app.scoring`` and
``app.validation``; this module only handles widgets, state and presentation.
"""

from __future__ import annotations

import re
import tkinter as tk
from tkinter import font as tkfont, ttk
from typing import Any, Dict, List, Optional, Tuple

from app import ahp, scoring, sensitivity, validation
from app.models import (
    COMPOSITE_PRECISION,
    CR_THRESHOLD,
    DIMENSIONS,
    DIMENSION_NAMES,
    DETAIL_CE,
    HELP_CE,
    HELP_DL,
    HELP_MR,
    LIMITATION_NOTICE,
    MR_STAGES,
    NOTE_CE,
    NOTE_DL,
    NOTE_MR,
    SAATY_SCALE,
    WARNING_MR,
    AhpResult,
    Configuration,
    ConfigurationResult,
    default_configurations,
)

APP_TITLE = "AHP-Based HNDL Risk Score Calculator"
APP_SUBTITLE = "MSc Independent Research Project | University of York"

NAV_ITEMS: Tuple[Tuple[str, str], ...] = (
    ("Dashboard", "dashboard"),
    ("Configurations", "configurations"),
    ("AHP Weighting", "ahp"),
    ("Results", "results"),
    ("Sensitivity Analysis", "sensitivity"),
    ("Methodology / About", "methodology"),
)

BG = "#101b2b"
SIDEBAR = "#0d1624"
PANEL = "#18293d"
PANEL_ALT = "#1e3148"
ACCENT = "#4fb3b8"
TEXT = "#eaf2f5"
MUTED = "#9fb4c0"
ERROR = "#e08b8b"
WARN = "#e2bd6d"
OK = "#7fd1a3"
HEADING_FONT = ("DejaVu Sans", 9, "bold")


def full_names(text: str) -> str:
    """Expand dimension abbreviations (CE, MR, DL) to their full names."""
    return re.sub(r"\b(CE|MR|DL)\b", lambda match: DIMENSION_NAMES[match.group(1)], text)


class TreeHover:
    """Show the full text of a truncated table cell or heading on hover."""

    def __init__(self, tree: ttk.Treeview, headings: Dict[str, str]) -> None:
        self.tree = tree
        self.headings = headings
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
            text = self.headings[key] if "\u2026" in shown else ""
            target = ("heading", key)
        else:
            item = self.tree.identify_row(event.y)
            text = str(self.tree.set(item, key)) if item else ""
            cell_font = tkfont.nametofont("TkDefaultFont")
            text = text if cell_font.measure(text) > width - 12 else ""
            target = (item, key)
        if not text:
            self._hide()
        elif target != self.current:
            self._hide()
            self.current = target
            self._show(text, event.x_root, event.y_root)

    def _show(self, text: str, x: int, y: int) -> None:
        self.window = tk.Toplevel(self.tree)
        self.window.wm_overrideredirect(True)
        self.window.wm_geometry(f"+{x + 12}+{y + 16}")
        tk.Label(
            self.window, text=text, justify="left", wraplength=420,
            background=PANEL_ALT, foreground=TEXT, relief="solid", borderwidth=1, padx=8, pady=6,
        ).pack()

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
        self.window = tk.Toplevel(self.widget)
        self.window.wm_overrideredirect(True)
        if self.side == "right":
            x = self.widget.winfo_rootx() + self.widget.winfo_width() + 8
            y = self.widget.winfo_rooty()
        else:
            x = self.widget.winfo_rootx()
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.window.wm_geometry(f"+{x}+{y}")
        tk.Label(
            self.window, text=self.text, justify="left", wraplength=self.wraplength,
            background=PANEL_ALT, foreground=TEXT, relief="solid", borderwidth=1, padx=10, pady=8,
        ).pack()

    def _hide(self, _event: Optional[tk.Event] = None) -> None:
        if self.window is not None:
            self.window.destroy()
            self.window = None


class App(tk.Tk):
    """Main application window and controller."""

    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1080x720")
        self.minsize(900, 600)
        self.configure(background=BG)

        self.matrix = ahp.default_matrix()
        self.ahp_result: Optional[AhpResult] = None
        self.results: List[ConfigurationResult] = []
        self.errors: List[str] = []
        self.config_rows: List[Dict[str, Any]] = []
        self.matrix_comboboxes: Dict[Tuple[int, int], ttk.Combobox] = {}
        self.reciprocal_labels: Dict[Tuple[int, int], ttk.Label] = {}
        self.views: Dict[str, ttk.Frame] = {}
        self.trees: List[ttk.Treeview] = []

        self._configure_styles()
        self._build_layout()
        self._populate_configurations(default_configurations())
        self.refresh()
        self.show_view("dashboard")

    def _configure_styles(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", background=BG, foreground=TEXT, fieldbackground=PANEL)
        style.configure("TFrame", background=BG)
        style.configure("Sidebar.TFrame", background=SIDEBAR)
        style.configure("TLabel", background=BG, foreground=TEXT)
        style.configure("Sidebar.TLabel", background=SIDEBAR, foreground=TEXT)
        style.configure("Title.TLabel", background=BG, foreground=TEXT, font=("DejaVu Sans", 20, "bold"))
        style.configure("Heading.TLabel", background=BG, foreground=ACCENT, font=("DejaVu Sans", 12, "bold"))
        style.configure("Muted.TLabel", background=BG, foreground=MUTED, font=("DejaVu Sans", 9))
        style.configure("Error.TLabel", background=BG, foreground=ERROR)
        style.configure("Warn.TLabel", background=BG, foreground=WARN)
        style.configure("Ok.TLabel", background=BG, foreground=OK)
        style.configure("Card.TLabelframe", background=PANEL, foreground=ACCENT, borderwidth=1, relief="solid")
        style.configure("Card.TLabelframe.Label", background=PANEL, foreground=ACCENT, font=("DejaVu Sans", 10, "bold"))
        style.configure("Card.TLabel", background=PANEL, foreground=TEXT)
        style.configure("Card.TFrame", background=PANEL)
        style.configure("Card.Muted.TLabel", background=PANEL, foreground=MUTED, font=("DejaVu Sans", 9))
        style.configure("Card.Warn.TLabel", background=PANEL, foreground=WARN, font=("DejaVu Sans", 9))
        style.configure("TButton", padding=(10, 7), background=PANEL_ALT, foreground=TEXT)
        style.map("TButton", background=[("active", ACCENT)], foreground=[("active", SIDEBAR)])
        style.configure("TCheckbutton", background=PANEL, foreground=TEXT)
        style.map("TCheckbutton", background=[("active", PANEL)])
        style.configure("TEntry", fieldbackground="#f4f8fa", foreground="#102030")
        style.configure("TCombobox", fieldbackground="#f4f8fa", foreground="#102030")
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=TEXT, rowheight=28, borderwidth=0)
        style.configure("Treeview.Heading", background=PANEL_ALT, foreground=ACCENT, relief="flat", font=HEADING_FONT, padding=(6, 12))
        style.map("Treeview.Heading", background=[("active", "#28415f")])
        style.configure("Horizontal.TProgressbar", troughcolor="#0d1624", background=ACCENT)

    def _build_layout(self) -> None:
        container = ttk.Frame(self)
        container.pack(fill="both", expand=True)
        container.columnconfigure(1, weight=1)

        sidebar = tk.Frame(container, width=220, bg=SIDEBAR, padx=18, pady=18)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        tk.Label(sidebar, text="HNDL", bg=SIDEBAR, fg=ACCENT, font=("DejaVu Sans", 20, "bold")).pack(anchor="w")
        tk.Label(sidebar, text="Risk Score Calculator", bg=SIDEBAR, fg=TEXT, font=("DejaVu Sans", 10, "bold")).pack(anchor="w", pady=(0, 4))
        tk.Label(sidebar, text="AHP-weighted EHR assessment", bg=SIDEBAR, fg=MUTED, font=("DejaVu Sans", 9)).pack(anchor="w", pady=(0, 24))
        for label, key in NAV_ITEMS:
            tk.Button(
                sidebar,
                text=label,
                command=lambda item=key: self.show_view(item),
                bg=PANEL_ALT,
                fg=TEXT,
                activebackground=ACCENT,
                activeforeground=SIDEBAR,
                relief="flat",
                anchor="w",
                padx=10,
                pady=8,
                cursor="hand2",
            ).pack(fill="x", pady=3)
        tk.Label(
            sidebar,
            text=LIMITATION_NOTICE,
            bg=SIDEBAR,
            fg=MUTED,
            font=("DejaVu Sans", 8),
            wraplength=180,
            justify="left",
        ).pack(side="bottom", anchor="w")

        main = ttk.Frame(container)
        main.pack(side="right", fill="both", expand=True, padx=(8, 16), pady=16)
        self.banner = ttk.Label(main, text="", style="Error.TLabel", wraplength=780, justify="left")

        scroller = ScrollableFrame(main)
        scroller.pack(fill="both", expand=True)
        self.scroller = scroller
        scroller.bind("<<CanvasResized>>", lambda _: self._update_wraplengths())

        for label, key in NAV_ITEMS:
            view = ttk.Frame(scroller.inner)
            view.columnconfigure(0, weight=1)
            self.views[key] = view
        self._build_dashboard(self.views["dashboard"])
        self._build_configurations(self.views["configurations"])
        self._build_ahp(self.views["ahp"])
        self._build_results(self.views["results"])
        self._build_sensitivity(self.views["sensitivity"])
        self._build_methodology(self.views["methodology"])

    def _update_wraplengths(self) -> None:
        """Wrap long labels to the space remaining to the right of each label."""
        self.update_idletasks()
        available = self.scroller.canvas.winfo_width()
        origin = self.scroller.inner.winfo_rootx()

        def walk(widget: tk.Widget) -> None:
            for child in widget.winfo_children():
                if isinstance(child, ttk.Label):
                    # Labels created with a wraplength of 700+ are full-width text blocks.
                    if not hasattr(child, "_autowrap") and int(str(child.cget("wraplength")) or 0) >= 700:
                        child._autowrap = True
                    if getattr(child, "_autowrap", False):
                        offset = child.winfo_rootx() - origin
                        child.configure(wraplength=max(200, available - offset - 50))
                walk(child)

        walk(self.scroller.inner)
        self.banner.configure(wraplength=max(200, available - 20))

    def show_view(self, key: str) -> None:
        """Raise one navigation view and reset the scroll position."""
        for item_key, view in self.views.items():
            if item_key == key:
                view.pack(fill="x", anchor="n", padx=10, pady=6)
            else:
                view.pack_forget()
        self.scroller.canvas.yview_moveto(0)
        self.after_idle(self._update_wraplengths)

    def _build_dashboard(self, view: ttk.Frame) -> None:
        ttk.Label(view, text="At a glance...", style="Title.TLabel").pack(anchor="w")
        ttk.Label(view, text=APP_SUBTITLE, style="Muted.TLabel").pack(anchor="w", pady=(4, 0))
        ttk.Label(
            view,
            text="Navigate with the sidebar to edit inputs, inspect AHP judgements, review full results, or run sensitivity analysis.",
            style="Muted.TLabel",
            wraplength=820,
            justify="left",
        ).pack(anchor="w", pady=(4, 14))
        summary = ttk.LabelFrame(view, text="Current model status", style="Card.TLabelframe", padding=14)
        summary.pack(fill="x", pady=(0, 10))
        self.dashboard_status = ttk.Label(summary, text="", style="Card.TLabel", wraplength=780, justify="left")
        self.dashboard_status.pack(anchor="w")
        self.dashboard_detail = ttk.Label(summary, text="", style="Card.Muted.TLabel", wraplength=780, justify="left")
        self.dashboard_detail.pack(anchor="w", pady=(8, 0))

        cards = ttk.Frame(view)
        cards.pack(fill="x", pady=(6, 10))
        cards.columnconfigure(0, weight=1)
        cards.columnconfigure(1, weight=1)
        self.dashboard_cards: Dict[str, ttk.Label] = {}
        for column, (key, title) in enumerate((("A", "Configuration A"), ("B", "Configuration B"))):
            card = ttk.LabelFrame(cards, text=title, style="Card.TLabelframe", padding=14)
            card.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 8, 0))
            label = ttk.Label(card, text="", style="Card.TLabel", justify="left")
            label.pack(anchor="w")
            self.dashboard_cards[key] = label

        ttk.Label(view, text="Configuration comparison snapshot", style="Heading.TLabel").pack(anchor="w", pady=(10, 6))
        self.dashboard_tree = self._make_tree(view, ("configuration", "ce", "mr", "dl", "composite"), {
            "configuration": "Configuration", "ce": "Cryptographic Exposure", "mr": "Migration Readiness", "dl": "Data Longevity", "composite": "Composite R"
        }, height=3)

    def _build_configurations(self, view: ttk.Frame) -> None:
        ttk.Label(view, text="Configurations", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            view,
            text="Assess at least two hypothetical cloud-EHR configurations independently. Higher scores always indicate greater HNDL risk.",
            style="Muted.TLabel",
            wraplength=820,
            justify="left",
        ).pack(anchor="w", pady=(6, 12))
        self.config_container = ttk.Frame(view)
        self.config_container.pack(fill="x")
        controls = ttk.Frame(view)
        controls.pack(anchor="w", pady=10)
        ttk.Button(controls, text="Add configuration", command=self._add_blank_configuration).pack(side="left")
        ttk.Button(controls, text="Remove last", command=self._remove_last_configuration).pack(side="left", padx=8)
        ttk.Label(
            view,
            text="Incomplete configurations are excluded from comparison and sensitivity analysis and are listed as missing in their status line.",
            style="Muted.TLabel",
            wraplength=820,
            justify="left",
        ).pack(anchor="w", pady=(2, 0))


    def _add_configuration_row(self, configuration: Configuration) -> None:
        row: Dict[str, Any] = {}
        card = ttk.LabelFrame(self.config_container, text="EHR configuration", style="Card.TLabelframe", padding=12)
        card.pack(fill="x", pady=6)
        card.columnconfigure(1, weight=1)
        card.columnconfigure(2, weight=1)

        row["name"] = tk.StringVar(value=configuration.name)
        row["ce"] = tk.StringVar(value="" if configuration.ce_percent is None else str(configuration.ce_percent))
        row["mr"] = tk.StringVar()
        row["dl"] = tk.StringVar(value="" if configuration.dl_years is None else str(configuration.dl_years))
        row["indefinite"] = tk.BooleanVar(value=configuration.dl_indefinite)
        descriptions = [description for _, description in MR_STAGES]
        row["mr"].set(descriptions[configuration.mr_stage - 1] if configuration.mr_stage else descriptions[0])

        ttk.Label(card, text="Name", style="Card.TLabel").grid(row=0, column=0, sticky="w", pady=3)
        ttk.Entry(card, textvariable=row["name"], width=30).grid(row=0, column=1, sticky="ew", pady=3, columnspan=3)

        ce_label = ttk.Label(card, text="Cryptographic Exposure (%) \u24d8", style="Card.TLabel", wraplength=170, justify="left")
        ce_label.grid(row=1, column=0, sticky="w", pady=3)
        Tooltip(ce_label, f"{DETAIL_CE}\n\n{NOTE_CE}")
        ttk.Entry(card, textvariable=row["ce"], width=12).grid(row=1, column=1, sticky="w", pady=3)
        row["ce_score"] = ttk.Label(card, text="", style="Card.Muted.TLabel")
        row["ce_score"].grid(row=1, column=2, sticky="w", padx=12)
        ttk.Label(card, text=HELP_CE, style="Card.Muted.TLabel", wraplength=760, justify="left").grid(row=2, column=1, columnspan=3, sticky="w", pady=(0, 4))

        mr_label = ttk.Label(card, text="Migration Readiness planning stage \u24d8", style="Card.TLabel", wraplength=170, justify="left")
        mr_label.grid(row=4, column=0, sticky="nw", pady=3)
        Tooltip(mr_label, f"{WARNING_MR}\n\n{NOTE_MR}")
        ttk.Combobox(card, textvariable=row["mr"], values=descriptions, state="readonly", width=30).grid(row=4, column=1, sticky="ew", pady=3, columnspan=2)
        row["mr_score"] = ttk.Label(card, text="", style="Card.Muted.TLabel")
        row["mr_score"].grid(row=4, column=3, sticky="w", padx=12)
        ttk.Label(card, text=HELP_MR, style="Card.Muted.TLabel", wraplength=760, justify="left").grid(row=5, column=1, columnspan=3, sticky="w", pady=(0, 4))

        dl_label = ttk.Label(card, text="Data Longevity (years) \u24d8", style="Card.TLabel", wraplength=170, justify="left")
        dl_label.grid(row=8, column=0, sticky="w", pady=3)
        Tooltip(dl_label, NOTE_DL)
        row["dl_entry"] = ttk.Entry(card, textvariable=row["dl"], width=12)
        row["dl_entry"].grid(row=8, column=1, sticky="w", pady=3)
        ttk.Checkbutton(card, text="Indefinite (score 4)", variable=row["indefinite"]).grid(row=8, column=2, sticky="w", padx=12)
        row["dl_score"] = ttk.Label(card, text="", style="Card.Muted.TLabel")
        row["dl_score"].grid(row=8, column=3, sticky="w", padx=12)
        ttk.Label(card, text=HELP_DL, style="Card.Muted.TLabel", wraplength=760, justify="left").grid(row=9, column=1, columnspan=3, sticky="w", pady=(0, 4))

        row["status"] = ttk.Label(card, text="", style="Card.Muted.TLabel", wraplength=760, justify="left")
        row["status"].grid(row=11, column=0, columnspan=4, sticky="w", pady=(8, 0))
        row["widget"] = card
        self.config_rows.append(row)
        self.after_idle(self._update_wraplengths)
        for key in ("name", "ce", "mr", "dl", "indefinite"):
            row[key].trace_add("write", lambda *_: self.refresh())

    def _populate_configurations(self, configurations: Tuple[Configuration, ...]) -> None:
        for row in self.config_rows:
            row["widget"].destroy()
        self.config_rows.clear()
        for configuration in configurations:
            self._add_configuration_row(configuration)

    def _add_blank_configuration(self) -> None:
        self._add_configuration_row(Configuration(name=f"Configuration {len(self.config_rows) + 1}"))
        self.refresh()

    def _remove_last_configuration(self) -> None:
        if len(self.config_rows) <= 2:
            return
        self.config_rows.pop()["widget"].destroy()
        self.refresh()

    def _make_tree(self, parent: ttk.Frame, columns: Tuple[str, ...], headings: Dict[str, str], height: int) -> ttk.Treeview:
        tree = ttk.Treeview(parent, columns=columns, show="headings", height=height)
        for key in columns:
            tree.heading(key, text=headings[key], anchor="w")
            width = 200 if key in ("configuration", "interpretation") else 80
            if key in ("note", "missing"):
                width = 240
            tree.column(key, width=width, minwidth=60, anchor="w", stretch=True)
        tree.pack(fill="x", pady=(0, 8))
        tree.bind("<Configure>", lambda _: self._wrap_headings(tree, headings), add="+")
        TreeHover(tree, headings)
        self.trees.append(tree)
        return tree

    def _wrap_headings(self, tree: ttk.Treeview, headings: Dict[str, str]) -> None:
        """Wrap each heading over at most two lines, truncating beyond that."""
        heading_font = tkfont.Font(font=HEADING_FONT)
        for key, text in headings.items():
            limit = int(tree.column(key, "width")) - 20
            lines: List[str] = [""]
            for word in text.split():
                candidate = f"{lines[-1]} {word}".strip()
                if heading_font.measure(candidate) <= limit or not lines[-1]:
                    lines[-1] = candidate
                else:
                    lines.append(word)
            if len(lines) > 2:
                lines = [lines[0], " ".join(lines[1:])]
            while len(lines) == 2 and heading_font.measure(lines[1]) > limit and len(lines[1]) > 1:
                lines[1] = lines[1][:-2].rstrip() + "\u2026"
            tree.heading(key, text="\n".join(lines))

    def _build_ahp(self, view: ttk.Frame) -> None:
        ttk.Label(view, text="AHP weighting", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            view,
            text="Compare Cryptographic Exposure, Migration Readiness and Data Longevity using Saaty's scale. Only the upper triangle is edited; reciprocals and the diagonal are enforced automatically.",
            style="Muted.TLabel",
            wraplength=820,
            justify="left",
        ).pack(anchor="w", pady=(6, 12))
        matrix_frame = ttk.LabelFrame(view, text="Pairwise comparison matrix (row vs column)", style="Card.TLabelframe", padding=12)
        matrix_frame.pack(anchor="w")
        ttk.Label(matrix_frame, text="", width=14, style="Card.TLabel").grid(row=0, column=0)
        for column, dimension in enumerate(DIMENSIONS, start=1):
            ttk.Label(matrix_frame, text=DIMENSION_NAMES[dimension], style="Card.Muted.TLabel", wraplength=110, justify="left").grid(row=0, column=column, padx=6, pady=4, sticky="w")
        for row_index, row_dimension in enumerate(DIMENSIONS, start=1):
            ttk.Label(matrix_frame, text=DIMENSION_NAMES[row_dimension], style="Card.TLabel", wraplength=150, justify="left").grid(row=row_index, column=0, sticky="w", pady=4)
            for column_index in range(3):
                if row_index - 1 == column_index:
                    ttk.Label(matrix_frame, text="1", style="Card.TLabel").grid(row=row_index, column=column_index + 1, padx=6, sticky="w")
                elif row_index - 1 < column_index:
                    combo = ttk.Combobox(matrix_frame, values=[ahp.saaty_label(float(value)) for value in SAATY_SCALE], state="readonly", width=8)
                    combo.set(ahp.saaty_label(self.matrix[row_index - 1][column_index]))
                    combo.bind("<<ComboboxSelected>>", lambda _, i=row_index - 1, j=column_index, widget=combo: self._on_matrix_change(i, j, widget))
                    combo.grid(row=row_index, column=column_index + 1, padx=6, pady=4, sticky="w")
                    self.matrix_comboboxes[(row_index - 1, column_index)] = combo
                else:
                    label = ttk.Label(matrix_frame, text="", style="Card.Muted.TLabel", width=8, anchor="w")
                    label.grid(row=row_index, column=column_index + 1, padx=6, pady=4, sticky="w")
                    self.reciprocal_labels[(row_index - 1, column_index)] = label
        ttk.Button(matrix_frame, text="Reset to default judgements", command=self._reset_matrix).grid(row=4, column=0, columnspan=4, sticky="w", pady=(10, 0))

        metrics = ttk.LabelFrame(view, text="Derived weights and consistency", style="Card.TLabelframe", padding=12)
        metrics.pack(fill="x", pady=(8, 0))
        self.weight_labels = {}
        for key in DIMENSIONS:
            label = ttk.Label(metrics, text="", style="Card.TLabel")
            label.pack(anchor="w")
            self.weight_labels[key] = label
        self.consistency_labels = {}
        for name in ("lambda_max", "ci", "ri", "cr"):
            label = ttk.Label(metrics, text="", style="Card.Muted.TLabel")
            label.pack(anchor="w")
            self.consistency_labels[name] = label
        status_row = ttk.Frame(metrics, style="Card.TFrame")
        status_row.pack(anchor="w", fill="x", pady=(8, 0))
        self.consistency_status = ttk.Label(status_row, text="", style="Card.Warn.TLabel", wraplength=500, justify="left")
        self.consistency_status.pack(side="left")
        info = ttk.Label(status_row, text="\u24d8", style="Card.Muted.TLabel")
        info.pack(side="left", padx=(8, 0))
        Tooltip(info, "Consistency measures internal coherence of the pairwise judgements. It does not establish objective validity.", side="right")

    def _on_matrix_change(self, row: int, column: int, combo: ttk.Combobox) -> None:
        try:
            value = ahp.parse_saaty(combo.get())
            ahp.set_comparison(self.matrix, row, column, value)
        except ahp.AhpError as exc:
            self.errors.append(str(exc))
        self.refresh()

    def _reset_matrix(self) -> None:
        self.matrix = ahp.default_matrix()
        for (row, column), combo in self.matrix_comboboxes.items():
            combo.set(ahp.saaty_label(self.matrix[row][column]))
        self.refresh()

    def _build_results(self, view: ttk.Frame) -> None:
        ttk.Label(view, text="Results", style="Title.TLabel").pack(anchor="w")
        ttk.Label(view, text="Higher composite scores indicate greater HNDL prioritisation.", style="Muted.TLabel", wraplength=820, justify="left").pack(anchor="w", pady=(6, 12))
        self.results_tree = self._make_tree(view, ("configuration", "ce", "mr", "dl", "composite"), {
            "configuration": "Configuration", "ce": "Cryptographic Exposure score", "mr": "Migration Readiness score", "dl": "Data Longevity score", "composite": "Composite R"
        }, height=5)
        ttk.Label(view, text="Dimension contributions and composite explanation", style="Heading.TLabel").pack(anchor="w", pady=(10, 6))
        self.contributions_frame = ttk.Frame(view)
        self.contributions_frame.pack(fill="x")
        ttk.Label(view, text="Side-by-side comparison", style="Heading.TLabel").pack(anchor="w", pady=(16, 6))
        self.comparison_note = ttk.Label(view, text="", style="Muted.TLabel", wraplength=820, justify="left")
        self.comparison_note.pack(anchor="w", pady=(0, 6))
        self.comparison_tree = self._make_tree(view, ("configuration", "ce", "mr", "dl", "composite", "rank"), {
            "configuration": "Configuration", "ce": "Cryptographic Exposure", "mr": "Migration Readiness", "dl": "Data Longevity", "composite": "Composite R", "rank": "Rank / note"
        }, height=4)
        ttk.Label(view, text="Comparison is based on identical AHP weights unless the matrix is changed. Hypothetical configurations do not establish real-world predictive validity.", style="Muted.TLabel", wraplength=820, justify="left").pack(anchor="w")
        ttk.Label(view, text=LIMITATION_NOTICE, style="Warn.TLabel", wraplength=820, justify="left").pack(anchor="w", pady=(8, 0))

    def _build_sensitivity(self, view: ttk.Frame) -> None:
        ttk.Label(view, text="Sensitivity analysis", style="Title.TLabel").pack(anchor="w")
        ttk.Label(view, text="Deterministic one-at-a-time (OAT) analysis. Baseline results remain visible for comparison. Sensitivity analysis evaluates dependence on assumptions; it does not validate the model.", style="Muted.TLabel", wraplength=820, justify="left").pack(anchor="w", pady=(6, 12))
        ttk.Label(view, text="Judgement sensitivity", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(view, text="Each pairwise judgement is moved one Saaty step; its reciprocal follows.", style="TLabel", wraplength=820, justify="left").pack(anchor="w", pady=(0, 6))
        self.judgement_sensitivity_tree = self._make_tree(view, ("comparison", "change", "weights", "cr", "composites", "ranking", "margin", "tipping"), {
            "comparison": "Judgement", "change": "Change", "weights": "Weights (Cryptographic Exposure, Migration Readiness, Data Longevity)", "cr": "CR", "composites": "R per configuration", "ranking": "Ranking", "margin": "Margin", "tipping": "Ranking changed"
        }, height=7)
        ttk.Label(view, text="Scoring sensitivity", style="Heading.TLabel").pack(anchor="w", pady=(14, 0))
        ttk.Label(view, text="Each dimension score is moved by +/-1.", style="TLabel").pack(anchor="w", pady=(0, 6))
        self.score_sensitivity_tree = self._make_tree(view, ("configuration", "dimension", "original", "perturbed", "base", "new", "delta"), {
            "configuration": "Configuration", "dimension": "Dimension", "original": "Original score", "perturbed": "Perturbed score", "base": "Baseline R", "new": "New R", "delta": "Delta"
        }, height=8)

    def _build_methodology(self, view: ttk.Frame) -> None:
        ttk.Label(view, text="Methodology / About", style="Title.TLabel").pack(anchor="w")
        ttk.Label(view, text=APP_SUBTITLE, style="Muted.TLabel").pack(anchor="w", pady=(4, 0))
        ttk.Label(
            view,
            text="This system is the work of Nkeiruka Whenu, developed as part of the UoY MSc Independent Research Project.",
            style="Muted.TLabel",
            wraplength=820,
            justify="left",
        ).pack(anchor="w", pady=(4, 10))
        sections = [
            ("Scope", "This academic artefact assesses HNDL confidentiality risk for hypothetical cloud-based EHR configurations using three anchored dimensions: Cryptographic Exposure, Migration Readiness and Data Longevity. Higher scores always mean greater HNDL risk."),
            ("Scoring anchors", "Cryptographic Exposure: 0-25%=1, 25-50%=2, 50-75%=3, >75%=4 (RSA/ECC-dependent share). Migration Readiness: 1 approved roadmap with dated milestones/owners and pilots/testing; 2 approved roadmap with dated milestones/owners but no pilots/testing; 3 informal/draft plans only; 4 no documented plan. Data Longevity: <=10y=1, 10-20y=2, 20-30y=3, >30y or indefinite=4."),
            ("AHP and composite score", "Default reciprocal matrix (Cryptographic Exposure, Migration Readiness, Data Longevity): [[1,2,1/2],[1/2,1,1/4],[2,4,1]]. Weights are the normalised principal eigenvector (power iteration). Composite R = w_CE*s_CE + w_MR*s_MR + w_DL*s_DL. Expected default: Cryptographic Exposure 0.2857, Migration Readiness 0.1429, Data Longevity 0.5714, lambda_max 3.000, CI 0.000, RI 0.58, CR 0.000."),
            ("Limitations", LIMITATION_NOTICE + " The model is semi-quantitative; anchors/comparisons are researcher-derived and literature-informed; consistency does not establish validity; the weighted-sum model assumes independence; Migration Readiness is a readiness proxy; configurations are hypothetical; the model covers confidentiality only and does not predict CRQC arrival."),
        ]
        for title, body in sections:
            card = ttk.LabelFrame(view, text=title, style="Card.TLabelframe", padding=12)
            card.pack(fill="x", pady=6)
            ttk.Label(card, text=body, style="Card.TLabel", wraplength=780, justify="left").pack(anchor="w")

    def refresh(self) -> None:
        self.errors = []
        try:
            self.ahp_result = ahp.consistency(self.matrix)
        except (ahp.AhpError, ValueError) as exc:
            self.ahp_result = None
            self.errors.append(f"AHP weighting: {exc}")

        configurations: List[Configuration] = []
        for row in self.config_rows:
            name = str(row["name"].get()).strip() or "Unnamed configuration"
            try:
                configuration = validation.build_configuration(name, str(row["ce"].get()), str(row["mr"].get()), str(row["dl"].get()), bool(row["indefinite"].get()))
            except validation.InputError as exc:
                row["status"].configure(text=f"Invalid/incomplete: {exc}")
                self.errors.append(f"{name}: {exc}")
                row["ce_score"].configure(text="")
                row["mr_score"].configure(text="")
                row["dl_score"].configure(text="")
                continue
            configurations.append(configuration)
            row["status"].configure(text=validation.completeness_message(configuration))
            row["ce_score"].configure(text=f"score {scoring.score_ce_percent(configuration.ce_percent)}")
            row["mr_score"].configure(text=f"score {configuration.mr_stage}")
            row["dl_score"].configure(text=f"score {scoring.score_dl_years(configuration.dl_years, configuration.dl_indefinite)}")
            row["dl_entry"].configure(state="disabled" if configuration.dl_indefinite else "normal")

        self.results = []
        if self.ahp_result is not None:
            for configuration in configurations:
                try:
                    self.results.append(scoring.evaluate_configuration(configuration, self.ahp_result))
                except ValueError as exc:
                    self.errors.append(f"{configuration.name}: {exc}")

        self._update_matrix_view()
        self._update_results_view()
        self._update_dashboard(len(configurations), configurations)
        self._update_sensitivity_view()
        for tree in self.trees:
            tree.configure(height=max(1, len(tree.get_children())))
        self._update_banner()

    def _update_matrix_view(self) -> None:
        for (row, column), label in self.reciprocal_labels.items():
            label.configure(text=ahp.saaty_label(self.matrix[row][column]))
        if self.ahp_result is None:
            for label in self.weight_labels.values():
                label.configure(text="Weight: unavailable")
            for name, label in self.consistency_labels.items():
                label.configure(text=f"{name}: unavailable")
            self.consistency_status.configure(text="Consistency: unavailable")
            return
        result = self.ahp_result
        for index, key in enumerate(DIMENSIONS):
            self.weight_labels[key].configure(text=f"{DIMENSION_NAMES[key]}: {result.weights[index]:.4f}")
        self.consistency_labels["lambda_max"].configure(text=f"Lambda max: {result.lambda_max:.6f}")
        self.consistency_labels["ci"].configure(text=f"CI: {result.ci:.6f}")
        self.consistency_labels["ri"].configure(text=f"RI: {result.ri:.2f}")
        self.consistency_labels["cr"].configure(text=f"CR: {result.cr:.6f} (threshold {CR_THRESHOLD:.2f})")
        if result.is_consistent:
            self.consistency_status.configure(text="Consistent: CR <= 0.10. The judgements are internally coherent (not objectively validated).")
        else:
            self.consistency_status.configure(text="Review judgements: CR > 0.10. The application will not auto-modify judgements; review the matrix manually.")

    def _update_results_view(self) -> None:
        for tree in (self.results_tree, self.comparison_tree, self.dashboard_tree):
            for item in tree.get_children():
                tree.delete(item)
        for result in self.results:
            values = (result.configuration_name, *result.scores.as_tuple(), f"{result.composite:.{COMPOSITE_PRECISION}f}")
            self.results_tree.insert("", "end", values=values)
            self.dashboard_tree.insert("", "end", values=values)
        ranked = sorted(self.results, key=lambda item: item.composite, reverse=True)
        for position, result in enumerate(ranked, start=1):
            note = "Highest prioritisation score" if position == 1 else "Lower prioritisation score"
            if len(ranked) > 1 and abs(ranked[0].composite - ranked[-1].composite) < 1e-9:
                note = "Equal composite score"
            self.comparison_tree.insert("", "end", values=(result.configuration_name, *result.scores.as_tuple(), f"{result.composite:.{COMPOSITE_PRECISION}f}", f"#{position} - {note}"))
        if len(ranked) >= 2:
            diff = abs(ranked[0].composite - ranked[-1].composite)
            leader = ranked[0].configuration_name
            self.comparison_note.configure(text=f"Difference between highest and lowest composite score: {diff:.{COMPOSITE_PRECISION}f}. Higher prioritisation: {leader}. Same AHP weights apply to every configuration.")
        elif len(ranked) == 1:
            self.comparison_note.configure(text="Add and complete a second configuration to enable side-by-side comparison.")
        else:
            self.comparison_note.configure(text="No complete configurations are available for comparison.")

        for child in self.contributions_frame.winfo_children():
            child.destroy()
        if self.ahp_result is None:
            return
        for result in self.results:
            card = ttk.LabelFrame(self.contributions_frame, text=result.configuration_name, style="Card.TLabelframe", padding=10)
            card.pack(fill="x", pady=6)
            for index, key in enumerate(DIMENSIONS):
                contribution = result.contributions[index]
                ttk.Label(card, text=f"{DIMENSION_NAMES[key]}: weight {self.ahp_result.weights[index]:.4f} x score {result.scores.as_tuple()[index]} = contribution {contribution:.3f}", style="Card.TLabel").pack(anchor="w")
                ttk.Progressbar(card, maximum=4.0, value=contribution, length=440).pack(anchor="w", pady=(2, 6))
            ttk.Label(card, text=f"Composite HNDL risk score R = {result.composite:.{COMPOSITE_PRECISION}f} (continuous prioritisation index, 1-4 scale)", style="Card.Muted.TLabel").pack(anchor="w")

    def _update_dashboard(self, configuration_count: int, configurations: Sequence[Configuration]) -> None:
        for item in self.dashboard_tree.get_children():
            pass
        if self.ahp_result is None:
            self.dashboard_status.configure(text="AHP weighting unavailable. Review the pairwise comparisons to restore results.")
            self.dashboard_detail.configure(text="")
        else:
            status = f"AHP: {'Consistent' if self.ahp_result.is_consistent else 'Inconsistent'} (CR={self.ahp_result.cr:.3f}, threshold 0.10)\nComplete configurations: {len(self.results)} of {configuration_count}"
            if self.results:
                leader = max(self.results, key=lambda item: item.composite)
                status += f"\nHighest prioritisation: {leader.configuration_name} ({leader.composite:.{COMPOSITE_PRECISION}f})"
            self.dashboard_status.configure(text=status)
            self.dashboard_detail.configure(text="Dashboard shows a snapshot only. Use Results for contributions and Sensitivity Analysis for OAT perturbations.")
        cards = list(self.dashboard_cards.values())
        for index, card in enumerate(cards):
            if index < len(configurations):
                cfg = configurations[index]
                if cfg.is_complete and self.ahp_result is not None:
                    result = scoring.evaluate_configuration(cfg, self.ahp_result)
                    text = f"{cfg.name}\nCryptographic Exposure {result.scores.ce}\nMigration Readiness {result.scores.mr}\nData Longevity {result.scores.dl}\nComposite R = {result.composite:.{COMPOSITE_PRECISION}f}\nStatus: {validation.completeness_message(cfg)}"
                else:
                    text = f"{cfg.name}\nStatus: {validation.completeness_message(cfg)}"
            else:
                text = "No configuration loaded."
            card.configure(text=text)

    def _update_sensitivity_view(self) -> None:
        for tree in (self.judgement_sensitivity_tree, self.score_sensitivity_tree):
            for item in tree.get_children():
                tree.delete(item)
        if not self.results or self.ahp_result is None:
            return
        score_rows: List[sensitivity.ScoringSensitivityRow] = []
        for result in self.results:
            score_rows.extend(sensitivity.scoring_sensitivity(result.configuration_name, result.scores.as_tuple(), self.ahp_result.weights))
        for row in score_rows:
            self.score_sensitivity_tree.insert("", "end", values=(row.configuration_name, full_names(row.dimension), row.original_score, row.perturbed_score, f"{row.baseline_composite:.3f}", f"{row.perturbed_composite:.3f}", f"{row.delta:+.3f}"))

        judgement_rows = sensitivity.judgement_sensitivity(self.matrix, self.results)
        for row in judgement_rows:
            self.judgement_sensitivity_tree.insert("", "end", values=(
                full_names(row.comparison),
                f"{ahp.saaty_label(row.original_value)} -> {ahp.saaty_label(row.perturbed_value)}",
                ", ".join(f"{value:.3f}" for value in row.weights),
                f"{row.cr:.3f}",
                ", ".join(f"{value:.3f}" for _, value in row.composites),
                " > ".join(row.ranking),
                "n/a" if row.margin is None else f"{row.margin:.3f}",
                "TIPPING POINT" if row.ranking_changed else "No",
            ))

    def _update_banner(self) -> None:
        if self.errors:
            unique = list(dict.fromkeys(self.errors))
            self.banner.configure(text="Issues: " + " | ".join(unique[:4]), style="Error.TLabel")
        elif self.ahp_result is not None and not self.ahp_result.is_consistent:
            self.banner.configure(text="Warning: pairwise judgements may require review (CR > 0.10).", style="Warn.TLabel")
        else:
            self.banner.pack_forget()
            return
        if not self.banner.winfo_manager():
            self.banner.pack(fill="x", pady=(0, 10), before=self.scroller)


def main() -> None:
    """Create the application window and start the Tk event loop."""
    App().mainloop()


if __name__ == "__main__":
    main()
