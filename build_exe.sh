#!/bin/bash
echo "Baue EXE / Binary mit PyInstaller..."
pip install -r requirements.txt
pyinstaller --noconfirm --onefile --windowed --name "HubschrauberPersisch" --add-data "phone:phone" main.py
echo "Fertig! Binary liegt in dist/"
