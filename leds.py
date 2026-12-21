#!/usr/bin/env python3
# Kanner Kreations Jumbotron - light strips (WS2812B on GPIO 18).
# Until the strips are wired and the light library is installed, every call here does nothing.
import threading, time, math, os
HERE = os.path.dirname(os.path.abspath(__file__))
def _count():
    try: return int(open(os.path.join(HERE, 'led_count.txt')).read().strip())
    except Exception: return 60
COUNT = _count(); BRIGHT = 90   # brightness is capped (0-255) so one power supply runs everything
ORANGE = (248, 101, 33); BLUE = (0, 70, 140); RED = (220, 0, 0); WHITE = (255, 255, 255)
strip = None
try:
    from rpi_ws281x import PixelStrip, Color
    strip = PixelStrip(COUNT, 18, 800000, 10, False, BRIGHT, 0); strip.begin()
except Exception:
    strip = None
STATE = {'fx': 'idle', 'since': time.time(), 'color': RED}
def set_fx(fx, color=None):
    if fx not in ('idle', 'horn', 'opp', 'pp', 'pk', 'en', 'win', 'off', 'alert'): return
    STATE['fx'] = fx; STATE['since'] = time.time()
    if fx == 'alert':  # flight tracker alert: flashes for 8 seconds in the chosen color (red unless told otherwise)
        try: STATE['color'] = tuple(int(color[i:i + 2], 16) for i in (0, 2, 4)) if color and len(color) == 6 else RED
        except ValueError: STATE['color'] = RED
try:
    import power_watch as _POWER   # once the supply has dipped, the lights run dimmer to stay inside the 3 A budget
except Exception:
    _POWER = None
def _cap():
    if strip and _POWER:
        try: strip.setBrightness(_POWER.led_cap(BRIGHT))
        except Exception: pass
def _px(i, c, k=1.0):
    strip.setPixelColor(i, Color(int(c[0] * k), int(c[1] * k), int(c[2] * k)))
def _frame(t):
    fx, age = STATE['fx'], time.time() - STATE['since']
    if fx == 'horn' and age > 45: set_fx('idle'); fx = 'idle'      # the horn is 45 seconds
    if fx == 'opp' and age > 4: set_fx('idle'); fx = 'idle'
    if fx == 'win' and age > 240: set_fx('idle'); fx = 'idle'
    if fx == 'alert' and age > 8: set_fx('idle'); fx = 'idle'
    for i in range(COUNT):
        if fx == 'idle': _px(i, BLUE if (i // 6) % 2 else ORANGE, 0.25 + 0.1 * math.sin(t * 1.2))
        elif fx == 'horn': _px(i, ORANGE if ((i + int(t * 30)) // 5) % 2 else BLUE, 1.0)
        elif fx == 'win':   # wild orange/blue mix: random flicker, only the two team colors
            r = (math.sin(i * 12.9898 + int(t * 14) * 78.233) * 43758.5453) % 1.0
            _px(i, ORANGE if r > 0.5 else BLUE, 0.25 + 0.75 * ((r * 7) % 1.0))
        elif fx == 'opp': _px(i, RED, max(0.05, 1 - age / 1.5) if age < 1.5 else 0.1)
        elif fx == 'pp': _px(i, RED, 0.35 + 0.35 * math.sin(t * 3))
        elif fx == 'pk': _px(i, BLUE, 0.35 + 0.35 * math.sin(t * 3))
        elif fx == 'alert':
            if STATE['color'] == (0, 0, 0): _px(i, (255, 0, 0) if ((i * 7 + int(t * 20)) % 60) < 20 else (255, 200, 0) if ((i * 7 + int(t * 20)) % 60) < 40 else (0, 120, 255), 1.0)  # rainbow
            else: _px(i, STATE['color'], 1.0 if int(t * 6) % 2 else 0.15)
        elif fx == 'en': _px(i, RED if int(t * 4) % 2 else (0, 0, 0), 1.0)
        else: _px(i, (0, 0, 0))
    _cap()
    strip.show()
def _loop():
    while True:
        try: _frame(time.time())
        except Exception: pass
        time.sleep(1 / 30)
if strip is not None: threading.Thread(target=_loop, daemon=True).start()
