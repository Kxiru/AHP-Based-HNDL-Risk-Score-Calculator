"""Tkinter user interface for the AHP-Based HNDL Risk Score Calculator.

This module contains the initial application scaffold; the configuration,
AHP weighting, results and sensitivity views are added in the next stage.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

APP_TITLE = "AHP-Based HNDL Risk Score Calculator"
APP_SUBTITLE = "MSc Independent Research Project | University of York"


def main() -> None:
    """Create the root window and start the Tk event loop."""
    root = tk.Tk()
    root.title(APP_TITLE)
    root.geometry("900x560")
    root.minsize(720, 460)
    root.configure(background="#101b2b")

    style = ttk.Style()
    style.configure("Title.TLabel", background="#101b2b", foreground="#f2f7fa", font=("DejaVu Sans", 20, "bold"))
    style.configure("Subtitle.TLabel", background="#101b2b", foreground="#7fbfc4", font=("DejaVu Sans", 11))

    frame = ttk.Frame(root, padding=48, style="TFrame")
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text=APP_TITLE, style="Title.TLabel").pack(anchor="w")
    ttk.Label(frame, text=APP_SUBTITLE, style="Subtitle.TLabel").pack(anchor="w", pady=(6, 28))
    ttk.Label(
        frame,
        text=(
            "Application scaffold ready. Configuration inputs, AHP weighting, "
            "results and sensitivity views are added in the next development stage."
        ),
        style="Subtitle.TLabel",
        wraplength=700,
        justify="left",
    ).pack(anchor="w")

    root.mainloop()


if __name__ == "__main__":
    main()
