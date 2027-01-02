"""Entry point for the AHP-Based HNDL Risk Score Calculator.

Run from the project root with ``python main.py`` to open the GUI, or give a
subcommand (analyse, sensitivity, export, interactive, version) to use the
command-line interface. ``python main.py --help`` lists them.
"""

import sys


def run() -> int:
    if len(sys.argv) > 1:
        from app.cli import main as cli_main

        return cli_main()
    from app.gui import main as gui_main

    gui_main()
    return 0


if __name__ == "__main__":
    sys.exit(run())
