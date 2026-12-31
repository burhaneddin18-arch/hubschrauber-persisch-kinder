#!/usr/bin/env python3
"""
Hubschrauber-Kinderspiel – Persische Buchstaben lernen
Steuerung: Tastatur ODER Handy-Sensoren (Gyroskop + Accelerometer + Näherung)
"""

import sys
import math
import json
import socket
import asyncio
from pathlib import Path

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QProgressBar, QFrame, QMessageBox
)
from PyQt6.QtCore import Qt, QTimer, QPointF, QRectF, pyqtSignal, QObject
from PyQt6.QtGui import (
    QPainter, QColor, QFont, QPen, QBrush, QLinearGradient,
    QPixmap, QImage
)
from PyQt6.QtNetwork import QHostAddress

# QR + TTS
import qrcode
from io import BytesIO

try:
    import pyttsx3
    HAS_TTS = True
except ImportError:
    HAS_TTS = False

from city import City, PERSIAN_LETTERS

# ---------------------------------------------------------------------------
# Sensor-Filter (aus Skill)
# ---------------------------------------------------------------------------
def low_pass(prev: float, new: float, alpha: float = 0.18) -> float:
    return prev * (1 - alpha) + new * alpha


# ---------------------------------------------------------------------------
# WebSocket Server (aiohttp) – läuft parallel über qasync
# ---------------------------------------------------------------------------
class SensorServer(QObject):
    data_received = pyqtSignal(dict)
    client_connected = pyqtSignal(bool)

    def __init__(self, port: int = 8765):
        super().__init__()
        self.port = port
        self._clients = set()

    async def start(self):
        from aiohttp import web
        app = web.Application()
        app.router.add_get("/ws", self._websocket_handler)
        # Phone HTML
        phone_dir = Path(__file__).parent / "phone"
        app.router.add_static("/", phone_dir, show_index=True)

        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "0.0.0.0", self.port)
        await site.start()
        print(f"[SensorServer] läuft auf Port {self.port}")

    async def _websocket_handler(self, request):
        from aiohttp import web
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        self._clients.add(ws)
        self.client_connected.emit(True)
        try:
            async for msg in ws:
                if msg.type == web.WSMsgType.TEXT:
                    try:
                        data = json.loads(msg.data)
                        self.data_received.emit(data)
                    except json.JSONDecodeError:
                        pass
                elif msg.type == web.WSMsgType.ERROR:
                    break
        finally:
            self._clients.discard(ws)
            if not self._clients:
                self.client_connected.emit(False)
        return ws


# ---------------------------------------------------------------------------
# Cockpit-Zeichenfläche
# ---------------------------------------------------------------------------
class CockpitView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(900, 550)
        self.heli_x = 400.0
        self.heli_alt = 180.0
        self.heli_yaw = 0.0          # Blickrichtung
        self.speed = 0.0
        self.city = City(num_buildings=14)
        self.target_letter = "ب"
        self.collected = []
        self.connected = False
        self.debug_sensors = {"beta": 0, "gamma": 0, "prox": 10}

    def set_target(self, letter: str):
        self.target_letter = letter
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()

        # Himmel
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0, QColor(135, 206, 250))
        grad.setColorAt(0.6, QColor(176, 226, 255))
        grad.setColorAt(1, QColor(200, 230, 200))
        p.fillRect(0, 0, w, h, grad)

        # Boden
        p.fillRect(0, int(h * 0.78), w, int(h * 0.22), QColor(90, 140, 70))

        # Hochhäuser (einfache Perspektiv-Näherung)
        horizon = h * 0.55
        for b in self.city.buildings:
            # relative Position zum Hubschrauber
            dx = b.x - self.heli_x
            # einfache "Kamera"
            screen_x = w / 2 + dx * 1.8
            # Höhe skaliert
            scale = 1.0 + (self.heli_alt - 100) * 0.002
            bh = b.height * 0.7 * scale
            bw = b.width * 0.7 * scale

            if screen_x < -200 or screen_x > w + 200:
                continue

            top = horizon - bh + (self.heli_alt - 150) * 0.3
            rect = QRectF(screen_x - bw / 2, top, bw, bh)

            # Gebäude
            color = QColor(70, 90, 130) if not b.collected else QColor(100, 160, 100)
            p.fillRect(rect, color)
            p.setPen(QPen(QColor(40, 50, 80), 2))
            p.drawRect(rect)

            # Buchstabe auf dem Dach
            if not b.collected:
                font = QFont("Arial", int(28 * scale))
                font.setBold(True)
                p.setFont(font)
                p.setPen(QColor(255, 220, 50))
                p.drawText(rect.adjusted(0, -40, 0, 0), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, b.letter)

        # Hubschrauber-Nase (Cockpit-Vordergrund)
        self._draw_heli_nose(p, w, h)

        # HUD
        self._draw_hud(p, w, h)

    def _draw_heli_nose(self, p: QPainter, w: int, h: int):
        # Dunkler Cockpit-Rahmen unten und seitlich
        p.fillRect(0, int(h * 0.72), w, int(h * 0.28), QColor(30, 30, 40, 220))
        # Seitliche "Fensterrahmen"
        p.fillRect(0, 0, 40, h, QColor(30, 30, 40, 180))
        p.fillRect(w - 40, 0, 40, h, QColor(30, 30, 40, 180))

        # Rotor-Andeutung oben
        p.setPen(QPen(QColor(60, 60, 70), 6))
        p.drawLine(w // 2 - 120, 30, w // 2 + 120, 30)

    def _draw_hud(self, p: QPainter, w: int, h: int):
        # Höhe
        p.setPen(QColor(255, 255, 255))
        p.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        p.drawText(50, h - 60, f"Höhe: {int(self.heli_alt)} m")
        p.drawText(50, h - 35, f"Geschw.: {self.speed:.1f}")

        # Verbindung
        if self.connected:
            p.setBrush(QColor(0, 200, 80))
            p.drawEllipse(w - 70, 20, 18, 18)
            p.drawText(w - 45, 35, "Handy")
        else:
            p.setBrush(QColor(200, 60, 60))
            p.drawEllipse(w - 70, 20, 18, 18)
            p.drawText(w - 45, 35, "kein Handy")


# ---------------------------------------------------------------------------
# Hauptfenster
# ---------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("🚁 Hubschrauber – Persische Buchstaben")
        self.resize(1100, 750)

        # Spielzustand
        self.pitch = 0.0
        self.roll = 0.0
        self.want_land = False
        self.target_letter = "ب"
        self.score = 0

        # UI
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(8, 8, 8, 8)

        # --- Obere Leiste: Zielbuchstabe + QR + Status ---
        top = QHBoxLayout()

        self.target_label = QLabel("Ziel: ب")
        self.target_label.setFont(QFont("Arial", 36, QFont.Weight.Bold))
        self.target_label.setStyleSheet("color: #ffcc00; background: #222; padding: 12px 24px; border-radius: 16px;")
        top.addWidget(self.target_label)

        self.speak_btn = QPushButton("🔊 Vorsprechen")
        self.speak_btn.setFont(QFont("Arial", 16))
        self.speak_btn.setMinimumHeight(60)
        self.speak_btn.clicked.connect(self.speak_target)
        top.addWidget(self.speak_btn)

        top.addStretch()

        self.qr_label = QLabel()
        self.qr_label.setFixedSize(140, 140)
        self.qr_label.setStyleSheet("background: white; border-radius: 8px;")
        top.addWidget(self.qr_label)

        self.conn_label = QLabel("Warte auf Handy…")
        self.conn_label.setFont(QFont("Arial", 14))
        top.addWidget(self.conn_label)

        layout.addLayout(top)

        # --- Cockpit-Ansicht ---
        self.view = CockpitView()
        layout.addWidget(self.view, stretch=1)

        # --- Untere Leiste ---
        bottom = QHBoxLayout()

        self.collected_label = QLabel("Gesammelt: ")
        self.collected_label.setFont(QFont("Arial", 18))
        bottom.addWidget(self.collected_label)

        bottom.addStretch()

        self.land_btn = QPushButton("🛬 LANDEN")
        self.land_btn.setFont(QFont("Arial", 20, QFont.Weight.Bold))
        self.land_btn.setMinimumSize(160, 70)
        self.land_btn.setStyleSheet("background: #e65100; color: white; border-radius: 12px;")
        self.land_btn.clicked.connect(self.try_land)
        bottom.addWidget(self.land_btn)

        self.up_btn = QPushButton("⬆️ HOCH")
        self.up_btn.setFont(QFont("Arial", 16))
        self.up_btn.setMinimumSize(100, 60)
        self.up_btn.clicked.connect(lambda: self.change_alt(25))
        bottom.addWidget(self.up_btn)

        self.down_btn = QPushButton("⬇️ RUNTER")
        self.down_btn.setFont(QFont("Arial", 16))
        self.down_btn.setMinimumSize(100, 60)
        self.down_btn.clicked.connect(lambda: self.change_alt(-25))
        bottom.addWidget(self.down_btn)

        layout.addLayout(bottom)

        # --- Fortschritt ---
        self.progress = QProgressBar()
        self.progress.setMaximum(8)
        self.progress.setValue(0)
        self.progress.setFormat("Buchstaben: %v / 8")
        self.progress.setMinimumHeight(28)
        layout.addWidget(self.progress)

        # Timer für Spielschleife
        self.timer = QTimer()
        self.timer.timeout.connect(self.game_tick)
        self.timer.start(50)  # 20 FPS

        # Sensor-Server
        self.sensor_server = SensorServer(port=8765)
        self.sensor_server.data_received.connect(self.on_sensor_data)
        self.sensor_server.client_connected.connect(self.on_connection_changed)

        # TTS
        self.tts = None
        if HAS_TTS:
            try:
                self.tts = pyttsx3.init()
                self.tts.setProperty("rate", 140)
            except Exception:
                self.tts = None

        # QR erzeugen
        self._make_qr()

        # Erstes Ziel
        self.next_target()

        # Tastatur
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    # ------------------------------------------------------------------
    def _local_ip(self) -> str:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
        except Exception:
            ip = "127.0.0.1"
        finally:
            s.close()
        return ip

    def _make_qr(self):
        ip = self._local_ip()
        # Phone lädt die Seite und verbindet per WebSocket
        url = f"http://{ip}:8765/index.html?ws=ws://{ip}:8765/ws"
        qr = qrcode.QRCode(box_size=4, border=2)
        qr.add_data(url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buffer = BytesIO()
        img.save(buffer, format="PNG")
        qimg = QImage.fromData(buffer.getvalue())
        pix = QPixmap.fromImage(qimg).scaled(130, 130, Qt.AspectRatioMode.KeepAspectRatio,
                                             Qt.TransformationMode.SmoothTransformation)
        self.qr_label.setPixmap(pix)
        self.qr_label.setToolTip(url)

    # ------------------------------------------------------------------
    def on_connection_changed(self, connected: bool):
        self.view.connected = connected
        if connected:
            self.conn_label.setText("✅ Handy verbunden")
            self.conn_label.setStyleSheet("color: #2e7d32; font-weight: bold;")
        else:
            self.conn_label.setText("Warte auf Handy…")
            self.conn_label.setStyleSheet("color: #c62828;")
        self.view.update()

    def on_sensor_data(self, data: dict):
        # Low-pass + Dead-zone
        beta = data.get("beta", 0.0)
        gamma = data.get("gamma", 0.0)
        prox = data.get("proximity", 10.0)

        self.pitch = low_pass(self.pitch, beta)
        self.roll = low_pass(self.roll, gamma)

        if abs(self.pitch) < 6:
            self.pitch = 0.0
        if abs(self.roll) < 6:
            self.roll = 0.0

        # Näherung = landen wollen
        if prox < 4.0:
            self.want_land = True
        else:
            self.want_land = False

        self.view.debug_sensors = {"beta": beta, "gamma": gamma, "prox": prox}

    # ------------------------------------------------------------------
    def game_tick(self):
        # Sensor → Bewegung
        # pitch > 0 = vorwärts
        self.view.speed = max(-2.0, min(6.0, self.pitch * 0.12))
        self.view.heli_x += self.view.speed * 1.8

        # roll → leichte seitliche Drift (oder Yaw)
        self.view.heli_x += self.roll * 0.15

        # Welt wrap
        if self.view.heli_x < 0:
            self.view.heli_x += self.view.city.world_width
        if self.view.heli_x > self.view.city.world_width:
            self.view.heli_x -= self.view.city.world_width

        # Auto-Land wenn gewollt und nah
        if self.want_land:
            self.try_land()

        self.view.update()

    def change_alt(self, delta: float):
        self.view.heli_alt = max(40, min(400, self.view.heli_alt + delta))
        self.view.update()

    def try_land(self):
        b = self.view.city.get_nearest_building(self.view.heli_x, self.view.heli_alt, max_dist=90)
        if b is None:
            return
        if b.letter == self.target_letter:
            b.collected = True
            self.score += 1
            self.view.collected.append(b.letter)
            self.collected_label.setText("Gesammelt: " + "  ".join(self.view.collected))
            self.progress.setValue(self.score)
            self.speak("آفرین! خیلی خوب")  # Bravo!
            if self.score >= 8:
                QMessageBox.information(self, "Geschafft!", "Du hast 8 Buchstaben gesammelt! 🎉")
                self.view.city.reset_collected()
                self.score = 0
                self.view.collected.clear()
                self.progress.setValue(0)
            self.next_target()
        else:
            self.speak("نه، این حرف نیست")  # Nein, das ist nicht der Buchstabe

    def next_target(self):
        import random
        # Nimm einen Buchstaben, der noch auf einem Gebäude ist
        available = [b.letter for b in self.view.city.buildings if not b.collected]
        if not available:
            available = PERSIAN_LETTERS
        self.target_letter = random.choice(available)
        self.view.set_target(self.target_letter)
        self.target_label.setText(f"Ziel: {self.target_letter}")
        self.speak_target()

    def speak_target(self):
        text = f"حالا حرف {self.target_letter} را پیدا کن"
        self.speak(text)

    def speak(self, text: str):
        if self.tts:
            try:
                self.tts.say(text)
                self.tts.runAndWait()
            except Exception:
                pass
        else:
            print("[TTS]", text)

    # ------------------------------------------------------------------
    # Tastatur-Fallback (zum Testen ohne Handy)
    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Up:
            self.pitch = 25
        elif key == Qt.Key.Key_Down:
            self.pitch = -15
        elif key == Qt.Key.Key_Left:
            self.roll = -20
        elif key == Qt.Key.Key_Right:
            self.roll = 20
        elif key == Qt.Key.Key_Space:
            self.try_land()
        elif key == Qt.Key.Key_Plus or key == Qt.Key.Key_Equal:
            self.change_alt(30)
        elif key == Qt.Key.Key_Minus:
            self.change_alt(-30)
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        key = event.key()
        if key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            self.pitch = 0
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            self.roll = 0
        else:
            super().keyReleaseEvent(event)


# ---------------------------------------------------------------------------
async def main_async():
    app = QApplication(sys.argv)

    # qasync Integration
    from qasync import QEventLoop
    loop = QEventLoop(app)
    asyncio.set_event_loop(loop)

    window = MainWindow()
    window.show()

    # Sensor-Server starten
    await window.sensor_server.start()

    with loop:
        loop.run_forever()


def main():
    try:
        import qasync
        asyncio.run(main_async())
    except ImportError:
        # Fallback ohne qasync (nur Tastatur)
        print("qasync nicht gefunden – starte nur mit Tastatursteuerung")
        app = QApplication(sys.argv)
        window = MainWindow()
        window.show()
        sys.exit(app.exec())


if __name__ == "__main__":
    main()
