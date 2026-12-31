# 🚁 Hubschrauber-Kinderspiel – Persische Buchstaben

Kind sitzt im Cockpit, steuert den Hubschrauber mit dem **Handy** (Gyroskop + Accelerometer + Näherungssensor) und sammelt persische Buchstaben von Hochhaus-Dächern.

## Schnellstart

```bash
cd heli_game
pip install -r requirements.txt
python main.py
```

1. Auf dem PC erscheint ein **QR-Code**.
2. Mit dem Handy den QR-Code scannen (gleiche WLAN-Netzwerk!).
3. Auf dem Handy „Sensoren starten“ drücken und Berechtigungen erlauben.
4. Handy neigen → Hubschrauber fliegt.
5. Hand nahe an die Oberseite des Handys halten → Landen versuchen.

## Steuerung

### Handy (empfohlen)
| Sensor              | Aktion                  |
|---------------------|-------------------------|
| Vorne neigen        | Vorwärts fliegen        |
| Hinten neigen       | Bremsen / zurück        |
| Links / Rechts      | Seitlich bewegen        |
| Hand nahe (Proximity) | Landen versuchen     |

### Tastatur (Fallback zum Testen)
- Pfeiltasten ↑↓←→
- Leertaste = Landen
- + / - = Höhe ändern

## Spielziel
Oben wird ein persischer Buchstabe angezeigt und vorgelesen.  
Fliege zu dem Hochhaus, das diesen Buchstaben auf dem Dach hat, und lande darauf.

## Dateien
- `main.py` – komplettes Spiel (Cockpit + Sensor-Server + TTS)
- `city.py` – Hochhäuser + Buchstaben
- `phone/index.html` – Handy-Sensor-Seite
- `requirements.txt`

## Tipps
- PC und Handy müssen im **gleichen WLAN** sein.
- Firewall: Port **8765** muss erreichbar sein.
- iPhone: Safari verwenden und Bewegungszugriff erlauben.
- Android: Chrome funktioniert in der Regel gut.
