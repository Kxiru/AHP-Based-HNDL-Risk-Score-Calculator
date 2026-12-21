#!/usr/bin/env bash
set -euo pipefail

sudo apt update
sudo apt install -y python3 python3-venv python3-tk git

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

python -c "import tkinter; print('Tk version:', tkinter.TkVersion)"
python -m unittest discover -s tests -v
printf 'Setup complete. Launch the app with: python main.py\n'
