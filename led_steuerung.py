"""Einfache Windows-Steuerung für den NETLED/IOTBTC54 Bluetooth-LED-Controller."""
import asyncio
import colorsys
import queue
import threading
import tkinter as tk
from tkinter import colorchooser, ttk

from bleak import BleakClient, BleakScanner

WRITE_UUID = "0000ff01-0000-1000-8000-00805f9b34fb"
TARGET_NAME = "IOTBTC54"
# Die Farbe muss als Farbwert für jede logische Strip-Zone gesendet werden.
# 20 Werte füllen bei diesem 2048-Pixel-Strip die gesamte Kette statt nur Zone 1.
COLOR_ZONES = 20
# Die ersten Szenen der dynamischen Liste des segmentbasierten IOTBTC54.
EFFECTS = ["Game", "Party", "Trend", "Sport", "Holiday", "Dating", "Meditation",
           "Work", "Birthday", "Dinner", "Iceland Blue", "Glacier Express",
           "Regenbogen", "Feuer", "Ozean", "Nordlicht", "Neon", "Kerzenlicht",
           "Blitz", "Lavalampe"]
SCENES = {
    1: (0x01, 0, 1, [(0x58,0xDE,0x61),(0x3C,0x64,0x64),(0x68,0xE4,0x64),(0x96,0x64,0x64)]),
    2: (0x03, 0, 1, [(0x0C,0x64,0x64),(0x1E,0x64,0x64),(0x5A,0x64,0x64),(0x6C,0xE4,0x64),(0x96,0x64,0x64)]),
    3: (0x14, 0, 1, [(0x50,0x64,0x64),(0x5D,0x64,0x64),(0x87,0x64,0x64)]),
    4: (0x05, 0, 1, [(0x85,0x64,0x64),(0x96,0xE4,0x50),(0x6B,0xD8,0x64),(0x59,0xE4,0x64)]),
    5: (0x02, 2, 1, [(0,0x64,0x64),(0x0F,0x64,0x64),(0x1E,0x64,0x64),(0x3C,0x64,0x64),(0x5A,0x64,0x64),(0x78,0x64,0x64),(0x88,0xE4,0x64)]),
    6: (0x09, 0, 1, [(0x1C,0xE4,0x64),(0x9A,0x63,0x64),(0xAA,0x64,0x64),(0x64,0xE4,0x64)]),
    7: (0x02, 0, 1, [(0x46,0xE3,0x64),(0x65,0xE4,0x64)]),
    8: (0x03, 0, 1, [(0x5A,0x37,0x64),(0,0,0x64)]),
    9: (0x08, 0, 1, [(0,0x64,0x64),(0x0F,0xE4,0x64),(0x1E,0x64,0x64)]),
    10: (0x06, 0, 1, [(0x1C,0x64,0x64),(0x13,0x64,0x64),(0xA8,0x64,0x64)]),
    11: (0x03, 0, 1, [(0x5A,0xE4,0x64),(0x67,0x64,0x64),(0x63,0xAC,0x64)]),
    12: (0x06, 0, 1, [(0x5C,0xE4,0x64),(0x4C,0xE4,0x64)]),
    # Zusätzliche Farbszenen: gleiche, vom Controller unterstützte Szenenengine,
    # aber mit eigenen Farbpaletten.
    13: (0x02, 2, 1, [(0,100,100),(30,100,100),(60,100,100),(90,100,100),(120,100,100),(150,100,100)]),
    14: (0x09, 0, 1, [(0,100,100),(12,100,100),(24,100,80)]),
    15: (0x03, 0, 1, [(95,100,100),(110,100,100),(125,100,70)]),
    16: (0x02, 0, 1, [(55,100,80),(75,100,100),(100,100,100)]),
    17: (0x0F, 0, 1, [(145,100,100),(160,100,80),(175,100,100)]),
    18: (0x01, 0, 1, [(10,100,100),(20,70,65),(30,50,35)]),
    19: (0x0B, 0, 1, [(0,0,100),(0,0,10),(120,30,100)]),
    20: (0x14, 0, 1, [(0,100,100),(170,100,80),(90,100,100)]),
}
PRESETS = [("Rot", "#ff0000"), ("Grün", "#00ff00"), ("Blau", "#0066ff"),
           ("Gelb", "#ffff00"), ("Violett", "#a000ff"), ("Türkis", "#00ffff"),
           ("Weiß", "#ffffff")]


def packet(payload, family=0x0A, sequence=0):
    """NETLED/IOTBT-Transport: 8-Byte-Kopf plus Controller-Befehl."""
    n = len(payload)
    return bytes((0, sequence & 255, 0x80, 0, n >> 8, n & 255, n + 1, family)) + bytes(payload)


def power_command(on):
    # Die Werbeanzeige des Controllers beginnt mit 0x56: segmentbasierter IOTBT.
    # Dieser Typ nutzt 0x3B, nicht das ältere 0x71-Protokoll.
    raw = bytearray((0x3B, 0x23 if on else 0x24, 0, 0, 0, 0, 0, 0, 0, 0x32, 0, 0))
    raw.append(sum(raw) & 255)
    return packet(raw, 0x0B)


def rgb_command(hex_color, brightness):
    """Setzt alle logischen Zonen des Strips auf dieselbe Farbe."""
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    hue, saturation = int(h * 180), int(s * 100)
    value = max(1, min(100, int(brightness * v)))
    raw = bytearray((0xE1, 0x03, 0, COLOR_ZONES, 0, 0, COLOR_ZONES))
    raw.extend((0xA1, hue, saturation, value) * COLOR_ZONES)
    return packet(raw, 0x0B)


def effect_command(effect, speed, brightness):
    """Szenenformat des segmentbasierten IOTBTC54; die Helligkeit ist controllerseitig 100%."""
    scene, mode1, mode2, palette = SCENES[effect]
    raw = bytearray((0xE1, 0x01, 0, 100, scene, mode1, mode2, 100,
                     max(1, min(100, speed)), 0, 0xA1, 0, 0, 0, len(palette)))
    for color in palette: raw.extend((0xA1, *color))
    return packet(raw, 0x0B)



class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("BT LED Steuerung – IOTBTC54")
        self.resizable(False, False)
        self.device = None
        self.events = queue.Queue()
        self.color = "#00aaff"
        self._build()
        self.after(100, self._poll)
        self.scan()

    def _build(self):
        box = ttk.Frame(self, padding=14); box.grid()
        ttk.Label(box, text="Bluetooth-LED-Strip", font=("Segoe UI", 15, "bold")).grid(columnspan=4, sticky="w")
        self.status = ttk.Label(box, text="Suche nach Controller …")
        self.status.grid(row=1, columnspan=4, pady=(3, 10), sticky="w")
        ttk.Button(box, text="Neu suchen", command=self.scan).grid(row=2, column=0, sticky="ew")
        self.device_label = ttk.Label(box, text="Kein Gerät gewählt", width=38)
        self.device_label.grid(row=2, column=1, columnspan=3, padx=(8, 0), sticky="w")

        ttk.Separator(box).grid(row=3, columnspan=4, pady=12, sticky="ew")
        self.power = ttk.Button(box, text="EIN", command=lambda: self.send("Einschalten", power_command(True)))
        self.power.grid(row=4, column=0, columnspan=2, sticky="ew", padx=(0, 4))
        ttk.Button(box, text="AUS", command=lambda: self.send("Ausschalten", power_command(False))).grid(row=4, column=2, columnspan=2, sticky="ew")

        ttk.Label(box, text="Farbe").grid(row=5, column=0, pady=(14, 4), sticky="w")
        self.color_button = tk.Button(box, text=self.color, bg=self.color, command=self.choose_color, width=10)
        self.color_button.grid(row=5, column=1, sticky="w", pady=(14, 4))
        for idx, (name, color) in enumerate(PRESETS):
            ttk.Button(box, text=name, command=lambda c=color: self.set_color(c)).grid(row=6 + idx // 4, column=idx % 4, padx=2, pady=2, sticky="ew")

        ttk.Label(box, text="Helligkeit").grid(row=8, column=0, pady=(14, 0), sticky="w")
        self.brightness = tk.IntVar(value=100)
        ttk.Scale(box, from_=1, to=100, variable=self.brightness, orient="horizontal", length=225).grid(row=8, column=1, columnspan=3, pady=(14, 0), sticky="ew")
        ttk.Button(box, text="Farbe anwenden", command=lambda: self.set_color(self.color)).grid(row=9, columnspan=4, pady=(6, 0), sticky="ew")

        ttk.Label(box, text="Dynamische Szene").grid(row=10, column=0, pady=(14, 0), sticky="w")
        self.effect = ttk.Combobox(box, values=EFFECTS, state="readonly", width=14); self.effect.current(0)
        self.effect.grid(row=10, column=1, sticky="w", pady=(14, 0))
        ttk.Label(box, text="Geschwindigkeit").grid(row=11, column=0, pady=(6, 0), sticky="w")
        self.speed = tk.IntVar(value=50)
        ttk.Scale(box, from_=1, to=100, variable=self.speed, orient="horizontal", length=225).grid(row=11, column=1, columnspan=3, pady=(6, 0), sticky="ew")
        ttk.Button(box, text="Szene starten", command=self.start_effect).grid(row=12, columnspan=4, pady=(6, 0), sticky="ew")

    def choose_color(self):
        _, value = colorchooser.askcolor(color=self.color, parent=self)
        if value: self.set_color(value)

    def set_color(self, value):
        self.color = value
        self.color_button.configure(text=value, bg=value)
        self.send("Farbe setzen", rgb_command(value, self.brightness.get()))

    def start_effect(self):
        effect = self.effect.current() + 1
        self.send(f"Szene: {EFFECTS[effect - 1]}", effect_command(effect, self.speed.get(), self.brightness.get()))

    def scan(self):
        self.status.config(text="Suche nach IOTBTC54 …")
        self.device = None
        threading.Thread(target=self._scan, daemon=True).start()

    def _scan(self):
        async def find():
            devices = await BleakScanner.discover(timeout=6)
            # Name ist laut realem Scan IOTBTC54; die Fallback-Suche deckt Varianten ab.
            return next((d for d in devices if (d.name or "").upper() == TARGET_NAME),
                        next((d for d in devices if "IOTBT" in (d.name or "").upper()), None))
        try: self.events.put(("scan", asyncio.run(find())))
        except Exception as exc: self.events.put(("error", f"Bluetooth-Suche fehlgeschlagen: {exc}"))

    def send(self, action, data):
        if not self.device:
            self.status.config(text="Kein Controller gefunden – bitte erst neu suchen.")
            return
        self.status.config(text=f"{action} …")
        threading.Thread(target=self._send, args=(action, data), daemon=True).start()

    def _send(self, action, data):
        async def write():
            async with BleakClient(self.device.address, timeout=12) as client:
                await client.write_gatt_char(WRITE_UUID, data, response=False)
        try:
            asyncio.run(write()); self.events.put(("sent", f"{action}: gesendet"))
        except Exception as exc:
            self.events.put(("error", f"{action} fehlgeschlagen: {exc}"))

    def _poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "scan":
                    self.device = value
                    if value:
                        self.device_label.config(text=f"{value.name or 'Unbenannt'}  ({value.address})")
                        self.status.config(text="Controller gefunden. Bereit.")
                    else: self.status.config(text="IOTBTC54 nicht gefunden. Strip einschalten und Handy-App schließen.")
                else: self.status.config(text=value)
        except queue.Empty: pass
        self.after(100, self._poll)

if __name__ == "__main__":
    App().mainloop()
