#!/usr/bin/env python3
"""
3D Hubschrauber-Kinderspiel mit Ursina Engine
- Echte 3D-Stadt, Berge, Horizont
- Handy-Sensoren über WebSocket (niedrige Latenz)
- Motorensound (Pitch je nach Geschwindigkeit)
- Persische Buchstaben auf Dächern
- QR-Code Verbindung
"""

from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController
import asyncio
import json
import socket
import math
import random
import threading
from pathlib import Path
from io import BytesIO

# QR
import qrcode
from PIL import Image as PILImage

# Optional TTS
try:
    import pyttsx3
    HAS_TTS = True
except ImportError:
    HAS_TTS = False

# ---------------------------------------------------------------------------
# Persische Buchstaben
# ---------------------------------------------------------------------------
PERSIAN_LETTERS = list("ابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهی")

# ---------------------------------------------------------------------------
# Sensor-Zustand (wird vom WebSocket-Thread gefüllt)
# ---------------------------------------------------------------------------
class SensorState:
    def __init__(self):
        self.beta = 0.0      # pitch
        self.gamma = 0.0     # roll
        self.alpha = 0.0     # yaw
        self.proximity = 10.0
        self.connected = False
        self.lock = threading.Lock()

    def update(self, data: dict):
        with self.lock:
            self.beta = data.get("beta", 0.0)
            self.gamma = data.get("gamma", 0.0)
            self.alpha = data.get("alpha", 0.0)
            self.proximity = data.get("proximity", 10.0)

    def get(self):
        with self.lock:
            return self.beta, self.gamma, self.alpha, self.proximity, self.connected

sensors = SensorState()

# ---------------------------------------------------------------------------
# WebSocket Server (aiohttp in eigenem Thread)
# ---------------------------------------------------------------------------
def start_ws_server(port=8765):
    async def _run():
        from aiohttp import web
        app = web.Application()

        async def ws_handler(request):
            ws = web.WebSocketResponse()
            await ws.prepare(request)
            sensors.connected = True
            print("[WS] Handy verbunden")
            try:
                async for msg in ws:
                    if msg.type == web.WSMsgType.TEXT:
                        try:
                            data = json.loads(msg.data)
                            sensors.update(data)
                        except Exception:
                            pass
            finally:
                sensors.connected = False
                print("[WS] Handy getrennt")
            return ws

        app.router.add_get("/ws", ws_handler)
        phone_dir = Path(__file__).parent / "phone"
        app.router.add_static("/", phone_dir, show_index=True)

        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "0.0.0.0", port)
        await site.start()
        print(f"[WS] Server auf Port {port}")
        while True:
            await asyncio.sleep(3600)

    def thread_target():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(_run())

    t = threading.Thread(target=thread_target, daemon=True)
    t.start()

# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------
def low_pass(prev, new, alpha=0.2):
    return prev * (1 - alpha) + new * alpha

def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip

def make_qr_texture(port=8765):
    ip = local_ip()
    url = f"http://{ip}:{port}/index.html?ws=ws://{ip}:{port}/ws"
    qr = qrcode.QRCode(box_size=6, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    path = Path("qr_temp.png")
    img.save(path)
    return str(path), url

# ---------------------------------------------------------------------------
# Spiel-Objekte
# ---------------------------------------------------------------------------
class Building(Entity):
    def __init__(self, position, height, letter, **kwargs):
        super().__init__(
            model="cube",
            scale=(random.uniform(3.5, 6), height, random.uniform(3.5, 6)),
            position=position,
            color=color.rgb(60 + random.randint(0, 40), 70 + random.randint(0, 30), 110 + random.randint(0, 40)),
            texture="white_cube",
            **kwargs
        )
        self.letter = letter
        self.collected = False
        self.height = height
        # Dach-Platte
        self.roof = Entity(
            parent=self,
            model="cube",
            scale=(1.15, 0.08, 1.15),
            y=0.52,
            color=color.rgb(40, 45, 60)
        )
        # Buchstabe als Text
        self.label = Text(
            text=letter,
            parent=self,
            y=0.65,
            scale=8,
            color=color.gold,
            billboard=True,
            origin=(0, 0)
        )

    def collect(self):
        self.collected = True
        self.color = color.rgb(60, 160, 90)
        self.label.color = color.lime
        self.label.text = "✓"


class Helicopter(Entity):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Einfacher Hubschrauber-Körper
        self.body = Entity(parent=self, model="cube", scale=(1.6, 0.6, 3.2), color=color.rgb(40, 120, 200))
        self.cabin = Entity(parent=self, model="cube", scale=(1.4, 0.7, 1.4), position=(0, 0.4, 0.6), color=color.rgb(30, 90, 160))
        self.tail = Entity(parent=self, model="cube", scale=(0.3, 0.3, 2.2), position=(0, 0.2, -2.2), color=color.rgb(40, 120, 200))
        self.rotor = Entity(parent=self, model="cube", scale=(4.5, 0.08, 0.25), position=(0, 0.85, 0), color=color.rgb(180, 180, 190))
        self.rotor2 = Entity(parent=self, model="cube", scale=(0.25, 0.08, 4.5), position=(0, 0.85, 0), color=color.rgb(180, 180, 190))
        self.speed = 0.0
        self.rotor_speed = 0.0

    def update_rotor(self, dt):
        self.rotor_speed = 20 + abs(self.speed) * 8
        self.rotor.rotation_y += self.rotor_speed * dt * 60
        self.rotor2.rotation_y += self.rotor_speed * dt * 60


# ---------------------------------------------------------------------------
# Haupt-App
# ---------------------------------------------------------------------------
app = Ursina(title="🚁 3D Hubschrauber – Persische Buchstaben", borderless=False, fullscreen=False)

# Himmel + Beleuchtung
Sky(color=color.rgb(100, 180, 255))
DirectionalLight(y=3, z=2, shadows=True)
AmbientLight(color=color.rgba(120, 140, 180, 0.6))

# Boden
ground = Entity(
    model="plane",
    scale=400,
    color=color.rgb(70, 140, 60),
    texture="white_cube",
    texture_scale=(80, 80),
    collider="box"
)

# Berge im Hintergrund (einfache Kegel)
for i in range(12):
    angle = i * 30
    dist = 120 + random.uniform(-20, 30)
    Entity(
        model="sphere",
        scale=(random.uniform(25, 45), random.uniform(18, 35), random.uniform(25, 45)),
        position=(math.cos(math.radians(angle)) * dist, random.uniform(-5, 5), math.sin(math.radians(angle)) * dist),
        color=color.rgb(80 + random.randint(0, 40), 90 + random.randint(0, 30), 70),
        texture="white_cube"
    )

# Stadt generieren
buildings = []
target_letter = random.choice(PERSIAN_LETTERS)
collected_count = 0
TARGET_GOAL = 8

def generate_city(n=16):
    global buildings
    for b in buildings:
        destroy(b)
    buildings.clear()
    letters = random.sample(PERSIAN_LETTERS, min(n, len(PERSIAN_LETTERS)))
    while len(letters) < n:
        letters.append(random.choice(PERSIAN_LETTERS))
    for i, letter in enumerate(letters):
        angle = (i / n) * 360 + random.uniform(-8, 8)
        dist = 25 + random.uniform(0, 50)
        x = math.cos(math.radians(angle)) * dist
        z = math.sin(math.radians(angle)) * dist
        h = random.uniform(8, 28)
        b = Building(position=(x, h / 2, z), height=h, letter=letter)
        buildings.append(b)

generate_city()

# Hubschrauber
heli = Helicopter(position=(0, 12, 0))

# Kamera folgt dem Hubschrauber (Third-Person)
camera.parent = heli
camera.position = (0, 4, -12)
camera.rotation_x = 12

# UI
qr_path, qr_url = make_qr_texture()
qr_entity = Entity(
    parent=camera.ui,
    model="quad",
    texture=qr_path,
    scale=(0.22, 0.22),
    position=(0.72, 0.38),
    z=-0.1
)

info_text = Text(
    text="Ziel: " + target_letter,
    parent=camera.ui,
    position=(-0.75, 0.42),
    scale=2.2,
    color=color.gold,
    origin=(-0.5, 0.5)
)

status_text = Text(
    text="Warte auf Handy…",
    parent=camera.ui,
    position=(0.72, 0.22),
    scale=1.3,
    color=color.red,
    origin=(0.5, 0.5)
)

score_text = Text(
    text="Gesammelt: 0 / 8",
    parent=camera.ui,
    position=(-0.75, 0.32),
    scale=1.5,
    color=color.azure,
    origin=(-0.5, 0.5)
)

help_text = Text(
    text="Pfeiltasten / WASD = fliegen   |   Leertaste = landen   |   Q/E = Höhe",
    parent=camera.ui,
    position=(0, -0.45),
    scale=1.2,
    color=color.white,
    origin=(0, 0)
)

# TTS
tts_engine = None
if HAS_TTS:
    try:
        tts_engine = pyttsx3.init()
        tts_engine.setProperty("rate", 145)
    except Exception:
        tts_engine = None

def speak(text):
    if tts_engine:
        try:
            tts_engine.say(text)
            tts_engine.runAndWait()
        except Exception:
            pass
    else:
        print("[TTS]", text)

def speak_target():
    speak(f"حالا حرف {target_letter} را پیدا کن")

# Steuerungs-Variablen
pitch_smooth = 0.0
roll_smooth = 0.0
yaw_smooth = 0.0

def next_target():
    global target_letter
    remaining = [b for b in buildings if not b.collected]
    if remaining:
        target_letter = random.choice(remaining).letter
    else:
        target_letter = random.choice(PERSIAN_LETTERS)
    info_text.text = "Ziel: " + target_letter
    speak_target()

def try_land():
    global collected_count, target_letter
    # Nächstes Gebäude in der Nähe und auf ähnlicher Höhe finden
    best = None
    best_d = 12.0
    for b in buildings:
        if b.collected:
            continue
        dx = heli.x - b.x
        dz = heli.z - b.z
        dist = math.sqrt(dx*dx + dz*dz)
        height_ok = abs(heli.y - b.height) < 6
        if dist < best_d and height_ok:
            best_d = dist
            best = b
    if best is None:
        return
    if best.letter == target_letter:
        best.collect()
        collected_count += 1
        score_text.text = f"Gesammelt: {collected_count} / {TARGET_GOAL}"
        speak("آفرین! خیلی خوب")
        if collected_count >= TARGET_GOAL:
            info_text.text = "🎉 Geschafft!"
            speak("آفرین! تمام شد")
        else:
            next_target()
    else:
        speak("نه، این حرف نیست")

# Tastatur-Fallback
def input(key):
    if key == "space":
        try_land()
    if key == "r":
        next_target()

# Update-Schleife
def update():
    global pitch_smooth, roll_smooth, yaw_smooth

    dt = time.dt
    beta, gamma, alpha, prox, connected = sensors.get()

    # Status-Anzeige
    if connected:
        status_text.text = "✅ verbunden"
        status_text.color = color.lime
    else:
        status_text.text = "Warte auf Handy…"
        status_text.color = color.red

    # Sensor-Glättung
    pitch_smooth = low_pass(pitch_smooth, beta, 0.15)
    roll_smooth = low_pass(roll_smooth, gamma, 0.15)

    # Tastatur-Fallback
    key_pitch = 0
    key_roll = 0
    key_alt = 0
    if held_keys["w"] or held_keys["up arrow"]:
        key_pitch = 25
    if held_keys["s"] or held_keys["down arrow"]:
        key_pitch = -15
    if held_keys["a"] or held_keys["left arrow"]:
        key_roll = -25
    if held_keys["d"] or held_keys["right arrow"]:
        key_roll = 25
    if held_keys["q"] or held_keys["e"]:
        key_alt = 8 if held_keys["q"] else -8

    # Kombinieren (Sensor hat Vorrang wenn verbunden)
    if connected:
        final_pitch = pitch_smooth
        final_roll = roll_smooth
    else:
        final_pitch = key_pitch
        final_roll = key_roll

    # Deadzone
    if abs(final_pitch) < 5:
        final_pitch = 0
    if abs(final_roll) < 5:
        final_roll = 0

    # Bewegung
    speed = max(-3, min(12, final_pitch * 0.25))
    heli.speed = speed
    heli.rotation_y += final_roll * dt * 1.8

    # Vorwärts in Blickrichtung
    forward = heli.forward
    heli.x += forward.x * speed * dt * 3
    heli.z += forward.z * speed * dt * 3

    # Höhe
    alt_input = 0
    if connected:
        # beta stark negativ = nach vorne = eher runter, oder wir nutzen Touch
        if prox < 4:
            try_land()
        # Zusätzlich: starkes Neigen nach hinten = steigen
        if final_pitch < -12:
            alt_input = 4
        elif final_pitch > 18:
            alt_input = -2
    alt_input += key_alt
    heli.y = max(3, min(45, heli.y + alt_input * dt * 4))

    # Rotor-Animation
    heli.update_rotor(dt)

    # Sanfte Kamera-Follow (etwas verzögert)
    camera.position = lerp(camera.position, Vec3(0, 4 + abs(speed)*0.1, -12 - speed*0.15), 6 * dt)

# ---------------------------------------------------------------------------
# Start
# ---------------------------------------------------------------------------
start_ws_server(8765)
print("QR-URL:", qr_url)
print("Steuerung: Handy neigen oder WASD / Pfeiltasten")
speak_target()

app.run()
