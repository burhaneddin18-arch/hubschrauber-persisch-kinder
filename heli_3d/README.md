# 🚁 3D Hubschrauber (Ursina Engine)

Echte 3D-Version des Kinderspiels.

## Features

- **Ursina Engine** (Panda3D) – echte 3D-Stadt, Berge, Horizont
- Freie Kamera / Third-Person-Ansicht hinter dem Hubschrauber
- Handy-Sensoren über WebSocket (niedrige Latenz)
- QR-Code Verbindung
- Persische Buchstaben auf den Dächern
- Motoren-Rotor-Animation
- Tastatur-Fallback (WASD + Q/E + Leertaste)

## Start

```bash
cd heli_3d
pip install -r requirements.txt
python main.py
```

1. QR-Code erscheint rechts oben
2. Mit dem Handy scannen (gleiches WLAN)
3. „Sensoren starten“ drücken
4. Handy neigen → fliegen

## Steuerung

| Handy / Tastatur          | Aktion              |
|--------------------------|---------------------|
| Vorne neigen / W         | Vorwärts            |
| Hinten neigen / S        | Bremsen             |
| Links/Rechts / A D       | Drehen              |
| Q / E                    | Höhe                |
| Touch / Leertaste        | Landen              |
