$ErrorActionPreference = 'Stop'

py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

python -c "import tkinter; print('Tk version:', tkinter.TkVersion)"
if ($LASTEXITCODE -ne 0) {
    Write-Host "tkinter is missing. Reinstall Python from python.org and select 'tcl/tk and IDLE'."
    exit 1
}

python -m unittest discover -s tests -v
Write-Host "Setup complete. Launch the app with: python main.py"
