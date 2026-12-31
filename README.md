# 🚁 Hubschrauber – Persische Buchstaben & Wörter

Moderne **Python + PyQt6** Desktop-App für Kinder.

## Features (alle Schritte)

- ✅ Moderne Qt-GUI mit Start-Screen
- ✅ Level-System (1 = Buchstaben, 2–3 = Wörter)
- ✅ Confetti + Erfolgs-Flash + Kamera-Shake
- ✅ Persische Wörter (آب، بابا، مامان، …)
- ✅ Handy-Sensor-Steuerung (Gyro + Accel + Proximity)
- ✅ QR-Code Verbindung
- ✅ Sprachausgabe (TTS)
- ✅ Animierter Rotor
- ✅ Tastatur-Fallback
- ✅ PyInstaller-Build-Skripte für Windows EXE

## Start

```bash
pip install -r requirements.txt
python main.py
```

## Windows EXE bauen

```bash
build_exe.bat
```
oder
```bash
pyinstaller --onefile --windowed --name HubschrauberPersisch --add-data "phone;phone" main.py
```

## Steuerung

| Handy                        | Aktion              |
|-----------------------------|---------------------|
| Vorne / Hinten neigen       | Vorwärts / Bremsen  |
| Links / Rechts neigen       | Seitlich            |
| Hand nahe / Touch           | Landen              |

**Tastatur:** Pfeiltasten + Leertaste + `+`/`-`
