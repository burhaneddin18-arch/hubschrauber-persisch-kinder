#!/usr/bin/env python3
"""
Hubschrauber-Kinderspiel – Moderne PyQt6 GUI
Persische Buchstaben lernen mit Handy-Sensor-Steuerung
"""

import sys
import math
import json
import socket
import asyncio
import random
from pathlib import Path
from io import BytesIO

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QProgressBar, QFrame, QMessageBox,
    QGraphicsDropShadowEffect, QSizePolicy, QStackedWidget
)
from PyQt6.QtCore import (
    Qt, QTimer, QPointF, QRectF, pyqtSignal, QObject, QPropertyAnimation,
    QEasingCurve, QSize
)
from PyQt6.QtGui import (
    QPainter, QColor, QFont, QPen, QBrush, QLinearGradient,
    QPixmap, QImage, QPainterPath, QRadialGradient, QFontDatabase
)

import qrcode

try:
    import pyttsx3
    HAS_TTS = True
except ImportError:
    HAS_TTS = False

from city import City, PERSIAN_LETTERS


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------
def low_pass(prev: float, new: float, alpha: float = 0.18) -> float:
    return prev * (1 - alpha) + new * alpha


def make_shadow(blur=18, color=QColor(0, 0, 0, 80)):
    shadow = QGraphicsDropShadowEffect()
    shadow.setBlurRadius(blur)
    shadow.setColor(color)
    shadow.setOffset(0, 4)
    return shadow


# ---------------------------------------------------------------------------
# Sensor Server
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
        phone_dir = Path(__file__).parent / "phone"
        app.router.add_static("/", phone_dir, show_index=True)

        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "0.0.0.0", self.port)
        await site.start()
        print(f"[SensorServer] Port {self.port}")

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
        finally:
            self._clients.discard(ws)
            if not self._clients:
                self.client_connected.emit(False)
        return ws


# ---------------------------------------------------------------------------
# Moderne Cockpit-Ansicht
# ---------------------------------------------------------------------------
class ModernCockpit(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(960, 580)
        self.heli_x = 400.0
        self.heli_alt = 180.0
        self.speed = 0.0
        self.city = City(num_buildings=14)
        self.target_letter = "ب"
        self.collected = []
        self.connected = False
        self.rotor_angle = 0.0
        self.time = 0.0

        # Animation timer for rotor + subtle effects
        self.anim_timer = QTimer(self)
        self.anim_timer.timeout.connect(self._animate)
        self.anim_timer.start(33)  # ~30 FPS

    def _animate(self):
        self.rotor_angle = (self.rotor_angle + 18 + abs(self.speed) * 4) % 360
        self.time += 0.033
        self.update()

    def set_target(self, letter: str):
        self.target_letter = letter
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        w, h = self.width(), self.height()

        # ---- Himmel (moderner Verlauf) ----
        sky = QLinearGradient(0, 0, 0, h * 0.7)
        sky.setColorAt(0.0, QColor(56, 140, 230))
        sky.setColorAt(0.45, QColor(130, 200, 255))
        sky.setColorAt(1.0, QColor(200, 230, 255))
        p.fillRect(0, 0, w, int(h * 0.78), sky)

        # Wolken (einfach)
        p.setBrush(QColor(255, 255, 255, 70))
        p.setPen(Qt.PenStyle.NoPen)
        for i, cx in enumerate([120, 380, 620, 880]):
            cy = 70 + math.sin(self.time * 0.4 + i) * 12
            p.drawEllipse(int(cx), int(cy), 90, 36)
            p.drawEllipse(int(cx + 30), int(cy - 10), 70, 30)

        # ---- Boden ----
        ground = QLinearGradient(0, h * 0.75, 0, h)
        ground.setColorAt(0, QColor(90, 160, 70))
        ground.setColorAt(1, QColor(60, 120, 50))
        p.fillRect(0, int(h * 0.75), w, int(h * 0.25), ground)

        # ---- Hochhäuser ----
        horizon = h * 0.58
        for b in self.city.buildings:
            dx = b.x - self.heli_x
            screen_x = w / 2 + dx * 1.85
            scale = 1.0 + (self.heli_alt - 120) * 0.0018
            bh = b.height * 0.68 * scale
            bw = b.width * 0.68 * scale

            if screen_x < -180 or screen_x > w + 180:
                continue

            top = horizon - bh + (self.heli_alt - 160) * 0.25
            rect = QRectF(screen_x - bw / 2, top, bw, bh)

            # Gebäudekörper
            if b.collected:
                base = QColor(80, 170, 110)
            else:
                base = QColor(55, 75, 120)

            grad = QLinearGradient(rect.left(), 0, rect.right(), 0)
            grad.setColorAt(0, base.lighter(120))
            grad.setColorAt(0.5, base)
            grad.setColorAt(1, base.darker(115))
            p.fillRect(rect, grad)

            # Fenster-Raster
            p.setPen(QPen(QColor(255, 220, 120, 90), 1))
            rows = max(3, int(bh / 18))
            cols = max(2, int(bw / 16))
            for r in range(rows):
                for c in range(cols):
                    wx = rect.left() + 6 + c * (bw / cols)
                    wy = rect.top() + 8 + r * (bh / rows)
                    p.fillRect(QRectF(wx, wy, 7, 9), QColor(255, 230, 140, 100))

            # Dach
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(40, 50, 70))
            p.drawRect(QRectF(rect.left() - 4, rect.top() - 8, bw + 8, 10))

            # Buchstabe auf dem Dach
            if not b.collected:
                font = QFont("Segoe UI", int(26 * scale), QFont.Weight.Bold)
                p.setFont(font)
                # Schatten
                p.setPen(QColor(0, 0, 0, 120))
                p.drawText(rect.adjusted(2, -42, 2, 0),
                           Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, b.letter)
                # Buchstabe
                p.setPen(QColor(255, 215, 40))
                p.drawText(rect.adjusted(0, -44, 0, 0),
                           Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, b.letter)

        # ---- Cockpit-Rahmen (modern) ----
        self._draw_cockpit_frame(p, w, h)

        # ---- HUD ----
        self._draw_hud(p, w, h)

    def _draw_cockpit_frame(self, p: QPainter, w: int, h: int):
        # Unterer Panel
        panel = QLinearGradient(0, h * 0.72, 0, h)
        panel.setColorAt(0, QColor(25, 28, 40, 230))
        panel.setColorAt(1, QColor(15, 17, 25, 250))
        p.fillRect(0, int(h * 0.72), w, int(h * 0.28), panel)

        # Seiten
        p.fillRect(0, 0, 36, h, QColor(20, 22, 32, 200))
        p.fillRect(w - 36, 0, 36, h, QColor(20, 22, 32, 200))

        # Rotor (animiert)
        cx, cy = w // 2, 28
        p.setPen(QPen(QColor(70, 75, 90), 5))
        p.drawLine(cx - 110, cy, cx + 110, cy)
        # Rotorblätter
        p.save()
        p.translate(cx, cy)
        p.rotate(self.rotor_angle)
        p.setPen(QPen(QColor(180, 185, 200), 4))
        p.drawLine(-95, 0, 95, 0)
        p.rotate(90)
        p.drawLine(-95, 0, 95, 0)
        p.restore()

        # Kleiner Hubschrauber-Körper-Hinweis
        p.setBrush(QColor(40, 45, 60))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(cx - 14, cy - 6, 28, 14)

    def _draw_hud(self, p: QPainter, w: int, h: int):
        # Höhe + Geschwindigkeit
        p.setPen(QColor(220, 230, 255))
        font = QFont("Segoe UI", 13, QFont.Weight.DemiBold)
        p.setFont(font)
        p.drawText(50, h - 55, f"⬆  {int(self.heli_alt)} m")
        p.drawText(50, h - 32, f"➤  {self.speed:.1f}")

        # Verbindungs-Status
        if self.connected:
            p.setBrush(QColor(40, 200, 110))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(w - 78, 18, 16, 16)
            p.setPen(QColor(40, 200, 110))
            p.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
            p.drawText(w - 55, 32, "verbunden")
        else:
            p.setBrush(QColor(220, 70, 70))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(w - 78, 18, 16, 16)
            p.setPen(QColor(220, 70, 70))
            p.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
            p.drawText(w - 55, 32, "kein Handy")


# ---------------------------------------------------------------------------
# Start-Screen
# ---------------------------------------------------------------------------
class StartScreen(QWidget):
    start_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1a237e, stop:1 #0d47a1);")

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(24)

        title = QLabel("🚁  Hubschrauber")
        title.setFont(QFont("Segoe UI", 42, QFont.Weight.Bold))
        title.setStyleSheet("color: white;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        subtitle = QLabel("Persische Buchstaben lernen")
        subtitle.setFont(QFont("Segoe UI", 18))
        subtitle.setStyleSheet("color: #bbdefb;")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle)

        layout.addSpacing(20)

        self.start_btn = QPushButton("▶  Spiel starten")
        self.start_btn.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        self.start_btn.setMinimumSize(280, 70)
        self.start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #ff9800, stop:1 #f57c00);
                color: white;
                border: none;
                border-radius: 18px;
                padding: 12px 32px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #ffb74d, stop:1 #ff9800);
            }
            QPushButton:pressed {
                background: #e65100;
            }
        """)
        self.start_btn.setGraphicsEffect(make_shadow(20, QColor(0, 0, 0, 100)))
        self.start_btn.clicked.connect(self.start_clicked.emit)
        layout.addWidget(self.start_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        hint = QLabel("Steuerung: Handy neigen  •  Tastatur als Fallback")
        hint.setFont(QFont("Segoe UI", 12))
        hint.setStyleSheet("color: #90caf9; margin-top: 16px;")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hint)


# ---------------------------------------------------------------------------
# Hauptfenster
# ---------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("🚁 Hubschrauber – Persische Buchstaben")
        self.resize(1120, 780)
        self.setStyleSheet("QMainWindow { background: #12141c; }")

        # Spielzustand
        self.pitch = 0.0
        self.roll = 0.0
        self.want_land = False
        self.target_letter = "ب"
        self.score = 0

        # Stacked: Start → Spiel
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        self.start_screen = StartScreen()
        self.start_screen.start_clicked.connect(self._start_game)
        self.stack.addWidget(self.start_screen)

        # --- Spiel-Widget ---
        game = QWidget()
        game.setStyleSheet("background: #12141c;")
        self.stack.addWidget(game)
        layout = QVBoxLayout(game)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # Top Bar
        top = QHBoxLayout()
        top.setSpacing(16)

        self.target_card = QFrame()
        self.target_card.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #1a237e, stop:1 #283593);
                border-radius: 16px;
                border: 2px solid #3949ab;
            }
        """)
        self.target_card.setGraphicsEffect(make_shadow(16))
        tc_layout = QHBoxLayout(self.target_card)
        tc_layout.setContentsMargins(20, 10, 20, 10)

        self.target_label = QLabel("Ziel: ب")
        self.target_label.setFont(QFont("Segoe UI", 32, QFont.Weight.Bold))
        self.target_label.setStyleSheet("color: #ffd54f; background: transparent;")
        tc_layout.addWidget(self.target_label)

        self.speak_btn = QPushButton("🔊")
        self.speak_btn.setFont(QFont("Segoe UI", 18))
        self.speak_btn.setFixedSize(54, 54)
        self.speak_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.speak_btn.setStyleSheet("""
            QPushButton {
                background: #3949ab;
                color: white;
                border-radius: 27px;
                border: none;
            }
            QPushButton:hover { background: #5c6bc0; }
        """)
        self.speak_btn.clicked.connect(self.speak_target)
        tc_layout.addWidget(self.speak_btn)

        top.addWidget(self.target_card)

        top.addStretch()

        # QR + Connection
        right = QVBoxLayout()
        right.setSpacing(6)

        self.qr_label = QLabel()
        self.qr_label.setFixedSize(130, 130)
        self.qr_label.setStyleSheet("""
            background: white;
            border-radius: 12px;
            border: 3px solid #3949ab;
        """)
        self.qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right.addWidget(self.qr_label, alignment=Qt.AlignmentFlag.AlignRight)

        self.conn_label = QLabel("Warte auf Handy…")
        self.conn_label.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        self.conn_label.setStyleSheet("color: #ef5350;")
        self.conn_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right.addWidget(self.conn_label)

        top.addLayout(right)
        layout.addLayout(top)

        # Cockpit
        self.view = ModernCockpit()
        self.view.setStyleSheet("border-radius: 12px;")
        layout.addWidget(self.view, stretch=1)

        # Bottom controls
        bottom = QHBoxLayout()
        bottom.setSpacing(12)

        self.collected_label = QLabel("Gesammelt: —")
        self.collected_label.setFont(QFont("Segoe UI", 16))
        self.collected_label.setStyleSheet("color: #e0e0e0;")
        bottom.addWidget(self.collected_label)

        bottom.addStretch()

        def make_btn(text, color, hover):
            btn = QPushButton(text)
            btn.setFont(QFont("Segoe UI", 15, QFont.Weight.Bold))
            btn.setMinimumSize(130, 58)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: {color};
                    color: white;
                    border: none;
                    border-radius: 14px;
                }}
                QPushButton:hover {{ background: {hover}; }}
                QPushButton:pressed {{ background: {color}; }}
            """)
            btn.setGraphicsEffect(make_shadow(12))
            return btn

        self.land_btn = make_btn("🛬  LANDEN", "#e65100", "#ff8a50")
        self.land_btn.clicked.connect(self.try_land)
        bottom.addWidget(self.land_btn)

        self.up_btn = make_btn("⬆  HOCH", "#1565c0", "#42a5f5")
        self.up_btn.clicked.connect(lambda: self.change_alt(28))
        bottom.addWidget(self.up_btn)

        self.down_btn = make_btn("⬇  RUNTER", "#1565c0", "#42a5f5")
        self.down_btn.clicked.connect(lambda: self.change_alt(-28))
        bottom.addWidget(self.down_btn)

        layout.addLayout(bottom)

        # Progress
        self.progress = QProgressBar()
        self.progress.setMaximum(8)
        self.progress.setValue(0)
        self.progress.setFormat("  Buchstaben: %v / 8")
        self.progress.setMinimumHeight(26)
        self.progress.setStyleSheet("""
            QProgressBar {
                background: #1e2130;
                border-radius: 8px;
                text-align: center;
                color: white;
                font-weight: bold;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #43a047, stop:1 #66bb6a);
                border-radius: 8px;
            }
        """)
        layout.addWidget(self.progress)

        # Timer
        self.timer = QTimer()
        self.timer.timeout.connect(self.game_tick)
        self.timer.start(50)

        # Sensor
        self.sensor_server = SensorServer(port=8765)
        self.sensor_server.data_received.connect(self.on_sensor_data)
        self.sensor_server.client_connected.connect(self.on_connection_changed)

        # TTS
        self.tts = None
        if HAS_TTS:
            try:
                self.tts = pyttsx3.init()
                self.tts.setProperty("rate", 145)
            except Exception:
                self.tts = None

        self._make_qr()
        self.next_target()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        # Start auf Start-Screen
        self.stack.setCurrentIndex(0)

    def _start_game(self):
        self.stack.setCurrentIndex(1)
        self.speak_target()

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
        url = f"http://{ip}:8765/index.html?ws=ws://{ip}:8765/ws"
        qr = qrcode.QRCode(box_size=5, border=2)
        qr.add_data(url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#1a237e", back_color="white")
        buffer = BytesIO()
        img.save(buffer, format="PNG")
        qimg = QImage.fromData(buffer.getvalue())
        pix = QPixmap.fromImage(qimg).scaled(120, 120, Qt.AspectRatioMode.KeepAspectRatio,
                                             Qt.TransformationMode.SmoothTransformation)
        self.qr_label.setPixmap(pix)
        self.qr_label.setToolTip(url)

    def on_connection_changed(self, connected: bool):
        self.view.connected = connected
        if connected:
            self.conn_label.setText("✅ Handy verbunden")
            self.conn_label.setStyleSheet("color: #66bb6a; font-weight: bold;")
        else:
            self.conn_label.setText("Warte auf Handy…")
            self.conn_label.setStyleSheet("color: #ef5350; font-weight: bold;")
        self.view.update()

    def on_sensor_data(self, data: dict):
        beta = data.get("beta", 0.0)
        gamma = data.get("gamma", 0.0)
        prox = data.get("proximity", 10.0)

        self.pitch = low_pass(self.pitch, beta)
        self.roll = low_pass(self.roll, gamma)

        if abs(self.pitch) < 6:
            self.pitch = 0.0
        if abs(self.roll) < 6:
            self.roll = 0.0

        self.want_land = prox < 4.0

    def game_tick(self):
        self.view.speed = max(-2.0, min(6.5, self.pitch * 0.13))
        self.view.heli_x += self.view.speed * 1.9
        self.view.heli_x += self.roll * 0.16

        if self.view.heli_x < 0:
            self.view.heli_x += self.view.city.world_width
        if self.view.heli_x > self.view.city.world_width:
            self.view.heli_x -= self.view.city.world_width

        if self.want_land:
            self.try_land()

    def change_alt(self, delta: float):
        self.view.heli_alt = max(45, min(420, self.view.heli_alt + delta))

    def try_land(self):
        b = self.view.city.get_nearest_building(self.view.heli_x, self.view.heli_alt, max_dist=95)
        if b is None:
            return
        if b.letter == self.target_letter:
            b.collected = True
            self.score += 1
            self.view.collected.append(b.letter)
            self.collected_label.setText("Gesammelt:  " + "   ".join(self.view.collected))
            self.progress.setValue(self.score)
            self.speak("آفرین! خیلی خوب")
            if self.score >= 8:
                QMessageBox.information(self, "Geschafft! 🎉",
                                        "Du hast alle 8 Buchstaben gesammelt!\nSuper gemacht!")
                self.view.city.reset_collected()
                self.score = 0
                self.view.collected.clear()
                self.progress.setValue(0)
                self.collected_label.setText("Gesammelt: —")
            self.next_target()
        else:
            self.speak("نه، این حرف نیست")

    def next_target(self):
        available = [b.letter for b in self.view.city.buildings if not b.collected]
        if not available:
            available = PERSIAN_LETTERS
        self.target_letter = random.choice(available)
        self.view.set_target(self.target_letter)
        self.target_label.setText(f"Ziel:  {self.target_letter}")

    def speak_target(self):
        self.speak(f"حالا حرف {self.target_letter} را پیدا کن")

    def speak(self, text: str):
        if self.tts:
            try:
                self.tts.say(text)
                self.tts.runAndWait()
            except Exception:
                pass
        else:
            print("[TTS]", text)

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Up:
            self.pitch = 28
        elif key == Qt.Key.Key_Down:
            self.pitch = -16
        elif key == Qt.Key.Key_Left:
            self.roll = -22
        elif key == Qt.Key.Key_Right:
            self.roll = 22
        elif key == Qt.Key.Key_Space:
            self.try_land()
        elif key in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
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
    app.setStyle("Fusion")

    from qasync import QEventLoop
    loop = QEventLoop(app)
    asyncio.set_event_loop(loop)

    window = MainWindow()
    window.show()

    await window.sensor_server.start()

    with loop:
        loop.run_forever()


def main():
    try:
        import qasync
        asyncio.run(main_async())
    except ImportError:
        print("qasync fehlt – starte nur mit Tastatur")
        app = QApplication(sys.argv)
        app.setStyle("Fusion")
        window = MainWindow()
        window.show()
        sys.exit(app.exec())


if __name__ == "__main__":
    main()
