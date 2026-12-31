# 🚁 Hubschrauber – Persische Buchstaben lernen

Moderne **Python + PyQt6** Desktop-App für Kinder.

Das Kind sitzt im Hubschrauber-Cockpit, steuert mit dem **Handy** (Gyroskop + Accelerometer + Näherungssensor) und sammelt persische Buchstaben von Hochhaus-Dächern.

## Features

- Moderne, kindgerechte Qt-Oberfläche
- Start-Screen
- Animierter Rotor
- Live-Stadt mit Hochhäusern und Buchstaben
- QR-Code Verbindung zum Handy
- Sprachausgabe (TTS) für persische Buchstaben
- Tastatur-Fallback zum Testen

## Installation & Start

```bash
pip install -r requirements.txt
python main.py
```

1. Auf dem PC erscheint der Start-Screen → **Spiel starten**
2. QR-Code mit dem Handy scannen (gleiches WLAN)
3. Auf dem Handy „Sensoren starten“ drücken
4. Handy neigen → fliegen
5. Hand nahe an die Oberseite → landen

## Steuerung

| Handy                        | Aktion              |
|-----------------------------|---------------------|
| Vorne / Hinten neigen       | Vorwärts / Bremsen  |
| Links / Rechts neigen       | Seitlich bewegen    |
| Hand nahe (Proximity)       | Landen              |

**Tastatur:** Pfeiltasten + Leertaste (Landen) + `+`/`-` (Höhe)

## Technik

- PyQt6 (moderne GUI)
- aiohttp + WebSocket (Handy-Sensoren)
- qrcode
- pyttsx3 (Sprachausgabe)
