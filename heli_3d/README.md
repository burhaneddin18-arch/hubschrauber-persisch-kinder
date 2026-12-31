# 🚁 3D Hubschrauber – Alle Features

Echte 3D-Version mit **Ursina Engine**.

## Alle Features

| Feature | Technik |
|---------|---------|
| Echte 3D-Stadt + Berge + Horizont | Ursina / Panda3D |
| Freie Third-Person-Kamera | folgt dem Hubschrauber |
| Handy-Sensoren (niedrige Latenz) | aiohttp WebSocket |
| QR-Code Verbindung | qrcode |
| **Motorensound** (Pitch ~ Speed) | pygame.mixer |
| **Mikrofon Lip-Sync** | sounddevice + numpy |
| Mund-Animation am Hubschrauber | reagiert auf Mic-Lautstärke |
| Kamera-Shake bei Erfolg/Fehler | |
| Partikel bei Sammlung | |
| Persische Buchstaben + Wörter | |
| TTS Sprachausgabe | pyttsx3 |
| Tastatur-Fallback | WASD + Q/E + Space |

## Start

```bash
pip install -r requirements.txt
python main.py
```

1. QR-Code rechts oben scannen (gleiches WLAN)
2. Auf dem Handy „Sensoren starten“
3. Handy neigen → fliegen
4. Leertaste oder Touch → landen
5. Ins Mikrofon sprechen → Mund am Hubschrauber öffnet sich

## Tasten

- **WASD / Pfeile** – fliegen
- **Q / E** – Höhe
- **Leertaste** – landen
- **R** – neues Ziel
- **M** – Mikrofon neu starten
