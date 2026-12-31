#!/usr/bin/env python3
"""
3D Hubschrauber-Kinderspiel – Ursina Engine
Alle Features:
- Echte 3D-Stadt, Berge, Horizont
- Handy-Sensoren (WebSocket, niedrige Latenz)
- Motorensound mit Pitch je nach Geschwindigkeit
- Mikrofon-Lautstärke (Lip-Sync / Feedback)
- QR-Code, TTS, Confetti-ähnlich (Partikel), Kamera-Shake
"""

from ursina import *
import asyncio
import json
import socket
import math
import random
import threading
import time as pytime
from pathlib import Path
from io import BytesIO

import numpy as np

# QR
import qrcode

# Audio
try:
    import pygame
    pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
    HAS_PYGAME = True
except Exception:
    HAS_PYGAME = False

try:
    import sounddevice as sd
    HAS_MIC = True
except Exception:
    HAS_MIC = False

# TTS
try:
    import pyttsx3
    HAS_TTS = True
except ImportError:
    HAS_TTS = False

# ---------------------------------------------------------------------------
PERSIAN_LETTERS = list("ابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهی")
PERSIAN_WORDS = ["آب", "بابا", "مامان", "سلام", "خوب", "نان", "شیر", "گل", "دوست", "خانه"]

# ---------------------------------------------------------------------------
class SensorState:
    def __init__(self):
        self.beta = 0.0
        self.gamma = 0.0
        self.alpha = 0.0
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
# Mikrofon-Lautstärke (für Lip-Sync / Feedback)
# ---------------------------------------------------------------------------
class MicVolume:
    def __init__(self):
        self.volume = 0.0
        self.lock = threading.Lock()
        self.running = False

    def start(self):
        if not HAS_MIC:
            return
        self.running = True
        def callback(indata, frames, time_info, status):
            vol = float(np.sqrt(np.mean(indata**2)))
            with self.lock:
                self.volume = min(1.0, vol * 8)

        def run():
            try:
                with sd.InputStream(callback=callback, channels=1, samplerate=16000, blocksize=1024):
                    while self.running:
                        pytime.sleep(0.05)
            except Exception as e:
                print("[Mic]", e)

        threading.Thread(target=run, daemon=True).start()

    def get(self):
        with self.lock:
            return self.volume

mic = MicVolume()

# ---------------------------------------------------------------------------
# Motorensound (einfacher synthetischer Ton + Pitch)
# ---------------------------------------------------------------------------
class EngineSound:
    def __init__(self):
        self.sound = None
        self.channel = None
        self.base_freq = 80
        if HAS_PYGAME:
            # Einfacher Sägezahn-ähnlicher Loop generieren
            sample_rate = 22050
            duration = 0.4
            t = np.linspace(0, duration, int(sample_rate * duration), False)
            wave = (0.3 * np.sign(np.sin(2 * np.pi * self.base_freq * t))).astype(np.float32)
            # Fade
            fade = np.linspace(0, 1, 500)
            wave[:500] *= fade
            wave[-500:] *= fade[::-1]
            stereo = np.column_stack((wave, wave))
            sound_array = (stereo * 32767).astype(np.int16)
            self.sound = pygame.sndarray.make_sound(sound_array)
            self.channel = self.sound.play(loops=-1)
            self.channel.set_volume(0.25)

    def update(self, speed: float):
        if not HAS_PYGAME or not self.channel:
            return
        # Pitch über Abspielgeschwindigkeit (pygame unterstützt set_volume, für Pitch nutzen wir volume + etwas Tricks)
        # Einfach: lauter und "schneller" wirkend bei höherer Speed
        vol = 0.15 + min(0.55, abs(speed) * 0.04)
        self.channel.set_volume(vol)

engine = EngineSound()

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
                            sensors.update(json.loads(msg.data))
                        except Exception:
                            pass
            finally:
                sensors.connected = False
            return ws

        app.router.add_get("/ws", ws_handler)
        phone_dir = Path(__file__).parent / "phone"
        app.router.add_static("/", phone_dir, show_index=True)
        runner = web.AppRunner(app)
        await runner.setup()
        await web.TCPSite(runner, "0.0.0.0", port).start()
        print(f"[WS] Port {port}")
        while True:
            await asyncio.sleep(3600)

    def target():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(_run())

    threading.Thread(target=target, daemon=True).start()

def low_pass(prev, new, alpha=0.18):
    return prev * (1 - alpha) + new * alpha

def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()

def make_qr(port=8765):
    ip = local_ip()
    url = f"http://{ip}:{port}/index.html?ws=ws://{ip}:{port}/ws"
    qr = qrcode.QRCode(box_size=5, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    path = Path("qr_temp.png")
    img.save(path)
    return str(path), url

# ---------------------------------------------------------------------------
# Gebäude
# ---------------------------------------------------------------------------
class Building(Entity):
    def __init__(self, position, height, letter, **kwargs):
        super().__init__(
            model="cube",
            scale=(random.uniform(3.2, 5.8), height, random.uniform(3.2, 5.8)),
            position=position,
            color=color.rgb(55 + random.randint(0, 35), 65 + random.randint(0, 25), 100 + random.randint(0, 40)),
            texture="white_cube",
            **kwargs
        )
        self.letter = letter
        self.collected = False
        self.height = height
        Entity(parent=self, model="cube", scale=(1.12, 0.07, 1.12), y=0.52, color=color.rgb(35, 40, 55))
        self.label = Text(text=letter, parent=self, y=0.68, scale=7.5, color=color.gold, billboard=True, origin=(0, 0))

    def collect(self):
        self.collected = True
        self.color = color.rgb(50, 150, 80)
        self.label.text = "✓"
        self.label.color = color.lime


class Helicopter(Entity):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.body = Entity(parent=self, model="cube", scale=(1.5, 0.55, 3.0), color=color.rgb(35, 110, 190))
        self.cabin = Entity(parent=self, model="cube", scale=(1.3, 0.65, 1.3), position=(0, 0.38, 0.55), color=color.rgb(25, 80, 150))
        self.tail = Entity(parent=self, model="cube", scale=(0.28, 0.28, 2.0), position=(0, 0.18, -2.0), color=color.rgb(35, 110, 190))
        self.rotor = Entity(parent=self, model="cube", scale=(4.2, 0.07, 0.22), position=(0, 0.8, 0), color=color.rgb(170, 175, 185))
        self.rotor2 = Entity(parent=self, model="cube", scale=(0.22, 0.07, 4.2), position=(0, 0.8, 0), color=color.rgb(170, 175, 185))
        # Einfacher "Mund" für Lip-Sync Feedback
        self.mouth = Entity(parent=self, model="cube", scale=(0.5, 0.08, 0.3), position=(0, 0.15, 1.4), color=color.rgb(200, 80, 80))
        self.speed = 0.0

    def update_visuals(self, dt, mic_vol=0.0):
        rotor_speed = 18 + abs(self.speed) * 9
        self.rotor.rotation_y += rotor_speed * dt * 60
        self.rotor2.rotation_y += rotor_speed * dt * 60
        # Mund öffnet sich mit Mikrofon-Lautstärke (Lip-Sync)
        self.mouth.scale_y = 0.05 + mic_vol * 0.45


# ---------------------------------------------------------------------------
app = Ursina(title="🚁 3D Hubschrauber – Alle Features", borderless=False)

Sky(color=color.rgb(90, 170, 250))
DirectionalLight(y=3, z=2, shadows=True)
AmbientLight(color=color.rgba(110, 130, 170, 0.55))

ground = Entity(model="plane", scale=420, color=color.rgb(65, 135, 55), texture="white_cube", texture_scale=(90, 90), collider="box")

# Berge
for i in range(14):
    ang = i * (360 / 14)
    dist = 130 + random.uniform(-25, 35)
    Entity(
        model="sphere",
        scale=(random.uniform(22, 48), random.uniform(16, 38), random.uniform(22, 48)),
        position=(math.cos(math.radians(ang)) * dist, random.uniform(-8, 4), math.sin(math.radians(ang)) * dist),
        color=color.rgb(75 + random.randint(0, 35), 85 + random.randint(0, 25), 65)
    )

buildings = []
target_letter = random.choice(PERSIAN_LETTERS)
collected_count = 0
TARGET_GOAL = 8
use_words = False

def generate_city(n=18, words=False):
    global buildings, use_words
    use_words = words
    for b in buildings:
        destroy(b)
    buildings.clear()
    items = random.sample(PERSIAN_WORDS if words else PERSIAN_LETTERS, min(n, 15 if words else 32))
    while len(items) < n:
        items.append(random.choice(PERSIAN_WORDS if words else PERSIAN_LETTERS))
    for i, item in enumerate(items):
        ang = (i / n) * 360 + random.uniform(-10, 10)
        dist = 22 + random.uniform(0, 55)
        x = math.cos(math.radians(ang)) * dist
        z = math.sin(math.radians(ang)) * dist
        h = random.uniform(7, 26)
        letter = item[0] if words else item
        b = Building(position=(x, h / 2, z), height=h, letter=letter)
        b.full = item
        buildings.append(b)

generate_city()

heli = Helicopter(position=(0, 14, 0))
camera.parent = heli
camera.position = (0, 4.2, -13)
camera.rotation_x = 14

# UI
qr_path, qr_url = make_qr()
Entity(parent=camera.ui, model="quad", texture=qr_path, scale=(0.2, 0.2), position=(0.74, 0.4), z=-0.1)

info_text = Text(text="Ziel: " + target_letter, parent=camera.ui, position=(-0.78, 0.43), scale=2.1, color=color.gold, origin=(-0.5, 0.5))
status_text = Text(text="Warte auf Handy…", parent=camera.ui, position=(0.74, 0.25), scale=1.25, color=color.red, origin=(0.5, 0.5))
score_text = Text(text="Gesammelt: 0 / 8", parent=camera.ui, position=(-0.78, 0.33), scale=1.4, color=color.azure, origin=(-0.5, 0.5))
mic_text = Text(text="Mic: ░░░░░", parent=camera.ui, position=(-0.78, 0.24), scale=1.2, color=color.orange, origin=(-0.5, 0.5))
help_text = Text(text="WASD / Pfeile = fliegen  |  Q/E = Höhe  |  Leertaste = landen  |  M = Mic an", parent=camera.ui, position=(0, -0.46), scale=1.15, color=color.white, origin=(0, 0))

# TTS
tts_engine = None
if HAS_TTS:
    try:
        tts_engine = pyttsx3.init()
        tts_engine.setProperty("rate", 145)
    except Exception:
        pass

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

pitch_s = roll_s = 0.0
shake = 0.0

def next_target():
    global target_letter
    rem = [b for b in buildings if not b.collected]
    if rem:
        b = random.choice(rem)
        target_letter = getattr(b, "full", b.letter)
    else:
        target_letter = random.choice(PERSIAN_LETTERS)
    info_text.text = "Ziel: " + target_letter
    speak_target()

def try_land():
    global collected_count, shake
    best, best_d = None, 11.0
    for b in buildings:
        if b.collected:
            continue
        d = math.sqrt((heli.x - b.x)**2 + (heli.z - b.z)**2)
        if d < best_d and abs(heli.y - b.height) < 5.5:
            best_d, best = d, b
    if not best:
        return
    ok = (getattr(best, "full", best.letter) == target_letter) or (best.letter == target_letter)
    if ok:
        best.collect()
        collected_count += 1
        score_text.text = f"Gesammelt: {collected_count} / {TARGET_GOAL}"
        shake = 0.4
        speak("آفرین! خیلی خوب")
        # Kleine Partikel
        for _ in range(12):
            Entity(model="sphere", scale=0.3, position=best.position + Vec3(0, best.height/2 + 1, 0),
                   color=color.random_color(), lifetime=1.2).animate_position(
                       best.position + Vec3(random.uniform(-4,4), random.uniform(3,8), random.uniform(-4,4)), duration=1.0)
        if collected_count >= TARGET_GOAL:
            info_text.text = "🎉 Geschafft!"
            speak("آفرین! تمام شد")
        else:
            next_target()
    else:
        shake = 0.6
        speak("نه، این حرف نیست")

def input(key):
    if key == "space":
        try_land()
    if key == "r":
        next_target()
    if key == "m":
        mic.start()
        print("Mikrofon gestartet")

def update():
    global pitch_s, roll_s, shake
    dt = time.dt
    beta, gamma, alpha, prox, connected = sensors.get()
    mic_vol = mic.get()

    # Mic-Anzeige
    bars = int(mic_vol * 8)
    mic_text.text = "Mic: " + "█" * bars + "░" * (8 - bars)

    if connected:
        status_text.text = "✅ verbunden"
        status_text.color = color.lime
    else:
        status_text.text = "Warte auf Handy…"
        status_text.color = color.red

    pitch_s = low_pass(pitch_s, beta)
    roll_s = low_pass(roll_s, gamma)

    key_p = key_r = key_a = 0
    if held_keys["w"] or held_keys["up arrow"]: key_p = 28
    if held_keys["s"] or held_keys["down arrow"]: key_p = -16
    if held_keys["a"] or held_keys["left arrow"]: key_r = -28
    if held_keys["d"] or held_keys["right arrow"]: key_r = 28
    if held_keys["q"]: key_a = 10
    if held_keys["e"]: key_a = -10

    final_p = pitch_s if connected else key_p
    final_r = roll_s if connected else key_r
    if abs(final_p) < 5: final_p = 0
    if abs(final_r) < 5: final_r = 0

    speed = max(-3.5, min(13, final_p * 0.28))
    heli.speed = speed
    heli.rotation_y += final_r * dt * 1.9
    fwd = heli.forward
    heli.x += fwd.x * speed * dt * 3.2
    heli.z += fwd.z * speed * dt * 3.2

    alt = key_a
    if connected:
        if prox < 4: try_land()
        if final_p < -14: alt += 5
        elif final_p > 20: alt -= 2
    heli.y = max(3.5, min(48, heli.y + alt * dt * 4.5))

    # Visuals + Sound
    heli.update_visuals(dt, mic_vol)
    engine.update(speed)

    # Kamera + Shake
    cam_target = Vec3(0, 4.2 + abs(speed)*0.08, -13 - speed*0.12)
    if shake > 0.05:
        cam_target += Vec3(random.uniform(-shake, shake), random.uniform(-shake, shake)*0.5, 0)
        shake *= 0.88
    camera.position = lerp(camera.position, cam_target, 7 * dt)

# Start
start_ws_server(8765)
mic.start()
print("QR:", qr_url)
print("Drücke M falls Mic nicht automatisch startet")
speak_target()
app.run()
