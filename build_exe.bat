@echo off
echo Baue Windows EXE mit PyInstaller...
pip install -r requirements.txt
pyinstaller --noconfirm --onefile --windowed --name "HubschrauberPersisch" --add-data "phone;phone" main.py
echo.
echo Fertig! Die EXE liegt in dist\HubschrauberPersisch.exe
pause
