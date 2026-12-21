"""Tkinter desktop interface for the AHP-Based HNDL Risk Score Calculator.

Mathematical and scoring logic lives in ``app.ahp``, ``app.scoring`` and
``app.validation``; this module only handles widgets, state and presentation.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, List, Optional, Tuple

from app import ahp, scoring, validation
from app.models import (
    COMPOSITE_PRECISION,
    CR_THRESHOLD,
    DIMENSIONS,
    DIMENSION_NAMES,
    LIMITATION_NOTICE,
    MR_STAGES,
    SAATY_SCALE,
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
PANEL = "#18293d"
ACCENT = "#4fb3b8"
TEXT = "#eaf2f5"
MUTED = "#9fb4c0"
ERROR = "#e08b8b"
WARN = "#e2bd6d"
OK = "#7fd1a3"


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
        self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")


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

        self._configure_styles()
        self._build_layout()
        self._populate_configurations(default_configurations())
        self.refresh()
        self.show_view("dashboard")

    def _configure_styles(self) -> None:
        style = ttk.Style()
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=TEXT)
        style.configure("Title.TLabel", background=BG, foreground=TEXT, font=("DejaVu Sans", 18, "bold"))
        style.configure("Heading.TLabel", background=BG, foreground=ACCENT, font=("DejaVu Sans", 12, "bold"))
        style.configure("Muted.TLabel", background=BG, foreground=MUTED)
        style.configure("Error.TLabel", background=BG, foreground=ERROR)
        style.configure("Warn.TLabel", background=BG, foreground=WARN)
        style.configure("Ok.TLabel", background=BG, foreground=OK)
        style.configure("Card.TLabelframe", background=PANEL, foreground=ACCENT)
        style.configure("Card.TLabelframe.Label", background=PANEL, foreground=ACCENT, font=("DejaVu Sans", 11, "bold"))
        style.configure("Card.TLabel", background=PANEL, foreground=TEXT)
        style.configure("Card.Muted.TLabel", background=PANEL, foreground=MUTED)
        style.configure("TButton", padding=(10, 6))
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=TEXT)
        style.configure("Treeview.Heading", foreground=ACCENT)

    def _build_layout(self) -> None:
        container = ttk.Frame(self)
        container.pack(fill="both", expand=True)
        container.columnconfigure(1, weight=1)

        sidebar = ttk.Frame(container, width=210)
        sidebar.pack(side="left", fill="y", padx=(16, 8), pady=16)
        sidebar.pack_propagate(False)
        ttk.Label(sidebar, text="HNDL RISK MODEL", style="Heading.TLabel").pack(anchor="w", pady=(4, 18))
        for label, key in NAV_ITEMS:
            ttk.Button(
                sidebar, text=label, command=lambda item=key: self.show_view(item)
            ).pack(fill="x", pady=3)

        main = ttk.Frame(container)
        main.pack(side="right", fill="both", expand=True, padx=(8, 16), pady=16)
        self.banner = ttk.Label(main, text="", style="Error.TLabel", wraplength=780, justify="left")
        self.banner.pack(fill="x", pady=(0, 10))

        scroller = ScrollableFrame(main)
        scroller.pack(fill="both", expand=True)
        self.scroller = scroller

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

    def show_view(self, key: str) -> None:
        """Raise one navigation view and reset the scroll position."""
        for item_key, view in self.views.items():
            if item_key == key:
                view.pack(fill="x", anchor="n", padx=10, pady=6)
            else:
                view.pack_forget()
        self.scroller.canvas.yview_moveto(0)

    def _build_dashboard(self, view: ttk.Frame) -> None:
        ttk.Label(view, text="Model dashboard", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            view,
            text=APP_SUBTITLE + " | " + LIMITATION_NOTICE,
            style="Muted.TLabel",
            wraplength=820,
            justify="left",
        ).pack(anchor="w", pady=(6, 18))
        self.dashboard_status = ttk.Label(
            view, text="", style="Heading.TLabel", wraplength=820, justify="left"
        )
        self.dashboard_status.pack(anchor="w", pady=(0, 10))
        ttk.Label(
            view,
            text=(
                "Use Configurations to enter hypothetical EHR deployments, AHP Weighting "
                "to inspect the judgements, and Results for the composite scores."
            ),
            style="Muted.TLabel",
            wraplength=820,
            justify="left",
        ).pack(anchor="w")

    def _build_configurations(self, view: ttk.Frame) -> None:
        ttk.Label(view, text="Configurations", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            view,
            text="Each configuration is assessed independently on CE, MR and DL. Higher scores mean greater HNDL risk.",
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

    def _add_configuration_row(self, configuration: Configuration) -> None:
        row: Dict[str, Any] = {}
        card = ttk.LabelFrame(self.config_container, text="EHR configuration", style="Card.TLabelframe", padding=12)
        card.pack(fill="x", pady=6)
        card.columnconfigure(1, weight=1)

        row["name"] = tk.StringVar(value=configuration.name)
        row["ce"] = tk.StringVar(value="" if configuration.ce_percent is None else str(configuration.ce_percent))
        row["mr"] = tk.StringVar()
        row["dl"] = tk.StringVar(value="" if configuration.dl_years is None else str(configuration.dl_years))
        row["indefinite"] = tk.BooleanVar(value=configuration.dl_indefinite)

        descriptions = [description for _, description in MR_STAGES]
        selected = descriptions[configuration.mr_stage - 1] if configuration.mr_stage else descriptions[0]
        row["mr"].set(selected)

        ttk.Label(card, text="Name", style="Card.TLabel").grid(row=0, column=0, sticky="w", pady=3)
        ttk.Entry(card, textvariable=row["name"], width=58).grid(row=0, column=1, sticky="ew", pady=3)

        ttk.Label(card, text="CE % (RSA/ECC-dependent)", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=3)
        ttk.Entry(card, textvariable=row["ce"], width=12).grid(row=1, column=1, sticky="w", pady=3)
        row["ce_score"] = ttk.Label(card, text="", style="Card.Muted.TLabel")
        row["ce_score"].grid(row=1, column=2, sticky="w", padx=12)

        ttk.Label(card, text="MR planning stage", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=3)
        ttk.Combobox(
            card, textvariable=row["mr"], values=descriptions, state="readonly", width=60
        ).grid(row=2, column=1, sticky="ew", pady=3)
        row["mr_score"] = ttk.Label(card, text="", style="Card.Muted.TLabel")
        row["mr_score"].grid(row=2, column=2, sticky="w", padx=12)

        ttk.Label(card, text="DL years", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=3)
        row["dl_entry"] = ttk.Entry(card, textvariable=row["dl"], width=12)
        row["dl_entry"].grid(row=3, column=1, sticky="w", pady=3)
        ttk.Checkbutton(
            card, text="Indefinite (score 4)", variable=row["indefinite"], style="TCheckbutton"
        ).grid(row=3, column=2, sticky="w", padx=12, pady=3)
        row["dl_score"] = ttk.Label(card, text="", style="Card.Muted.TLabel")
        row["dl_score"].grid(row=3, column=3, sticky="w", padx=12)

        row["status"] = ttk.Label(card, text="", style="Card.Muted.TLabel", wraplength=760, justify="left")
        row["status"].grid(row=4, column=0, columnspan=4, sticky="w", pady=(8, 0))
        row["widget"] = card
        self.config_rows.append(row)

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

    def _build_ahp(self, view: ttk.Frame) -> None:
        ttk.Label(view, text="AHP weighting", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            view,
            text=(
                "Row dimension is compared against column dimension. Changing one judgement "
                "automatically updates its reciprocal; the diagonal stays at 1."
            ),
            style="Muted.TLabel",
            wraplength=820,
            justify="left",
        ).pack(anchor="w", pady=(6, 12))

        matrix_frame = ttk.Frame(view)
        matrix_frame.pack(anchor="w")
        ttk.Label(matrix_frame, text="", width=16).grid(row=0, column=0)
        for column, dimension in enumerate(DIMENSIONS, start=1):
            ttk.Label(matrix_frame, text=dimension, style="Heading.TLabel", width=10).grid(row=0, column=column)
        for row_index, row_dimension in enumerate(DIMENSIONS, start=1):
            ttk.Label(matrix_frame, text=row_dimension, style="Heading.TLabel").grid(row=row_index, column=0, sticky="w")
            for column_index in range(3):
                if row_index - 1 == column_index:
                    ttk.Label(matrix_frame, text="1", style="Card.TLabel").grid(row=row_index, column=column_index + 1)
                elif row_index - 1 < column_index:
                    combo = ttk.Combobox(
                        matrix_frame,
                        values=[ahp.saaty_label(float(value)) for value in SAATY_SCALE],
                        state="readonly",
                        width=8,
                    )
                    combo.set(ahp.saaty_label(self.matrix[row_index - 1][column_index]))
                    combo.bind(
                        "<<ComboboxSelected>>",
                        lambda _, i=row_index - 1, j=column_index, widget=combo: self._on_matrix_change(i, j, widget),
                    )
                    combo.grid(row=row_index, column=column_index + 1, padx=3, pady=3)
                    self.matrix_comboboxes[(row_index - 1, column_index)] = combo
                else:
                    label = ttk.Label(matrix_frame, text="", style="Card.TLabel", width=8)
                    label.grid(row=row_index, column=column_index + 1, padx=3, pady=3)
                    self.reciprocal_labels[(row_index - 1, column_index)] = label

        ttk.Button(matrix_frame, text="Reset to default judgements", command=self._reset_matrix).grid(
            row=4, column=0, columnspan=4, sticky="w", pady=(10, 0)
        )
        ttk.Label(
            view,
            text=(
                "The default judgements are literature-informed researcher judgements, "
                "not universal or empirically established weights."
            ),
            style="Muted.TLabel",
            wraplength=820,
            justify="left",
        ).pack(anchor="w", pady=(10, 6))

        self.weight_labels: Dict[str, ttk.Label] = {}
        for key in DIMENSIONS:
            label = ttk.Label(view, text="", style="Heading.TLabel")
            label.pack(anchor="w")
            self.weight_labels[key] = label
        self.consistency_labels: Dict[str, ttk.Label] = {}
        for name in ("lambda_max", "ci", "ri", "cr"):
            label = ttk.Label(view, text="", style="Muted.TLabel")
            label.pack(anchor="w")
            self.consistency_labels[name] = label
        self.consistency_status = ttk.Label(view, text="", style="Warn.TLabel", wraplength=820, justify="left")
        self.consistency_status.pack(anchor="w", pady=(8, 0))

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
        ttk.Label(
            view,
            text="R = w_CE * s_CE + w_MR * s_MR + w_DL * s_DL. Higher scores mean greater HNDL prioritisation.",
            style="Muted.TLabel",
            wraplength=820,
            justify="left",
        ).pack(anchor="w", pady=(6, 12))

        self.results_tree = ttk.Treeview(
            view,
            columns=("configuration", "ce", "mr", "dl", "composite"),
            show="headings",
            height=6,
        )
        headings = {
            "configuration": "Configuration",
            "ce": "CE score",
            "mr": "MR score",
            "dl": "DL score",
            "composite": "Composite",
        }
        for key, text in headings.items():
            self.results_tree.heading(key, text=text)
            self.results_tree.column(key, width=180 if key == "configuration" else 100)
        self.results_tree.pack(fill="x")

        ttk.Label(view, text="Weighted contributions", style="Heading.TLabel").pack(anchor="w", pady=(18, 6))
        self.contributions_frame = ttk.Frame(view)
        self.contributions_frame.pack(fill="x")
        ttk.Label(
            view,
            text=(
                "This is a continuous prioritisation score, not a probability of breach and "
                "not a validated risk category. " + LIMITATION_NOTICE
            ),
            style="Muted.TLabel",
            wraplength=820,
            justify="left",
        ).pack(anchor="w", pady=(16, 0))

    def _build_sensitivity(self, view: ttk.Frame) -> None:
        ttk.Label(view, text="Sensitivity analysis", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            view,
            text="One-at-a-time scoring and weight sensitivity tables are added in the refinement stage.",
            style="Muted.TLabel",
            wraplength=820,
            justify="left",
        ).pack(anchor="w", pady=(6, 0))

    def _build_methodology(self, view: ttk.Frame) -> None:
        ttk.Label(view, text="Methodology / About", style="Title.TLabel").pack(anchor="w")
        ttk.Label(view, text=APP_SUBTITLE, style="Muted.TLabel").pack(anchor="w", pady=(6, 0))
        ttk.Label(view, text=LIMITATION_NOTICE, style="Warn.TLabel", wraplength=820, justify="left").pack(anchor="w", pady=(14, 0))
        ttk.Label(
            view,
            text="Full scoring anchors, AHP formulae and limitations are added in the refinement stage.",
            style="Muted.TLabel",
            wraplength=820,
            justify="left",
        ).pack(anchor="w", pady=(10, 0))

    def refresh(self) -> None:
        """Recompute all derived values and update every dependent view."""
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
                configuration = validation.build_configuration(
                    name,
                    str(row["ce"].get()),
                    str(row["mr"].get()),
                    str(row["dl"].get()),
                    bool(row["indefinite"].get()),
                )
            except validation.InputError as exc:
                row["status"].configure(text=f"Invalid input: {exc}")
                self.errors.append(f"{name}: {exc}")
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
        self._update_banner()
        self._update_dashboard(len(configurations))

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
            self.weight_labels[key].configure(
                text=f"{key} ({DIMENSION_NAMES[key]}): {result.weights[index]:.4f}"
            )
        self.consistency_labels["lambda_max"].configure(text=f"Lambda max: {result.lambda_max:.3f}")
        self.consistency_labels["ci"].configure(text=f"CI: {result.ci:.3f}")
        self.consistency_labels["ri"].configure(text=f"RI: {result.ri:.2f}")
        self.consistency_labels["cr"].configure(text=f"CR: {result.cr:.3f} (threshold {CR_THRESHOLD:.2f})")
        if result.is_consistent:
            self.consistency_status.configure(text="Consistent: CR < 0.10")
        else:
            self.consistency_status.configure(
                text="Review judgements: CR >= 0.10. Consistency measures coherence, not validity."
            )

    def _update_results_view(self) -> None:
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        for result in self.results:
            scores = result.scores.as_tuple()
            self.results_tree.insert(
                "",
                "end",
                values=(
                    result.configuration_name,
                    scores[0],
                    scores[1],
                    scores[2],
                    f"{result.composite:.{COMPOSITE_PRECISION}f}",
                ),
            )
        for child in self.contributions_frame.winfo_children():
            child.destroy()
        if self.ahp_result is None:
            return
        weights = self.ahp_result.weights
        for result in self.results:
            card = ttk.LabelFrame(
                self.contributions_frame,
                text=result.configuration_name,
                style="Card.TLabelframe",
                padding=10,
            )
            card.pack(fill="x", pady=6)
            for index, key in enumerate(DIMENSIONS):
                contribution = result.contributions[index]
                ttk.Label(
                    card,
                    text=f"{key}: {weights[index]:.4f} x {result.scores.as_tuple()[index]} = {contribution:.3f}",
                    style="Card.TLabel",
                ).pack(anchor="w")
                ttk.Progressbar(card, maximum=4.0, value=contribution, length=420).pack(anchor="w", pady=(2, 6))
            ttk.Label(
                card,
                text=f"Composite HNDL risk score: {result.composite:.{COMPOSITE_PRECISION}f}",
                style="Card.Muted.TLabel",
            ).pack(anchor="w")

    def _update_banner(self) -> None:
        if self.errors:
            self.banner.configure(text="Issues: " + " | ".join(self.errors), style="Error.TLabel")
        elif self.ahp_result is not None and not self.ahp_result.is_consistent:
            self.banner.configure(
                text="Warning: pairwise judgements may require review (CR >= 0.10).",
                style="Warn.TLabel",
            )
        else:
            self.banner.configure(text="")

    def _update_dashboard(self, configuration_count: int) -> None:
        if self.ahp_result is None:
            status = "AHP weighting unavailable - review the pairwise comparisons."
        else:
            status = (
                f"AHP weighting: {'consistent' if self.ahp_result.is_consistent else 'inconsistent'} "
                f"(CR = {self.ahp_result.cr:.3f}) | Complete configurations: {len(self.results)} "
                f"of {configuration_count}"
            )
            if self.results:
                leader = max(self.results, key=lambda result: result.composite)
                status += (
                    f" | Highest prioritisation score: {leader.configuration_name} "
                    f"({leader.composite:.{COMPOSITE_PRECISION}f})"
                )
        self.dashboard_status.configure(text=status)


def main() -> None:
    """Create the application window and start the Tk event loop."""
    App().mainloop()


if __name__ == "__main__":
    main()
