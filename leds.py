#!/usr/bin/env python3
# Kanner Kreations Jumbotron - light strip patterns (WS2812B on IO18).
# The strip goes around the box twice: ROW lights in the row by the screen, a few hidden inside the hole, ROW lights in the back row.
# This file only works out colors and hands them to lights_driver.py. Until the lights are set up, nothing happens.
import json, math, os, socket, threading, time
CONF = os.path.join(os.path.expanduser('~'), '.jumbotron-lights.json')   # outside the jumbotron folder, so updates keep it
ROW = 34; BRIGHT = 90; PORT = 8766
# LEDs show green much stronger than a screen does, so the screen's Islanders orange looks yellow here. These are mixed for the strip.
ORANGES = ((255, 70, 0), (255, 55, 0), (255, 42, 0), (255, 32, 0), (255, 22, 0)); ORANGE = ORANGES[2]
BLUES = ((0, 95, 180), (0, 70, 180), (0, 48, 180), (0, 28, 180), (0, 8, 180)); BLUE = BLUES[2]; RED = (220, 0, 0); WHITE = (255, 255, 255); GREEN = (0, 200, 0); OFF = (0, 0, 0)
def _load():
    c = {'total': 70, 'on': True, 'night': False, 'orange': 3, 'blue': 3, 'glow': 2}
    try: c.update({k: v for k, v in json.load(open(CONF)).items() if k in c})
    except Exception: pass
    return c
CFG = _load()
try: ORANGE = ORANGES[int(CFG['orange']) - 1]
except Exception: CFG['orange'] = 3
try: BLUE = BLUES[int(CFG['blue']) - 1]
except Exception: CFG['blue'] = 3
def _save():
    try:
        with open(CONF + '.tmp', 'w') as f: json.dump(CFG, f)
        os.replace(CONF + '.tmp', CONF)
    except Exception: pass
STATE = {'fx': 'idle', 'since': time.time(), 'color': RED}
LASTS = {'horn': 45, 'opp': 4, 'win': 240, 'alert': 8, 't_colors': 16, 't_ends': 300, 't_rows': 60, 't_chase': 30, 't_orange': 20, 't_blue': 20, 't_both': 30}
KEEP = ('idle', 'pp', 'pk', 'en', 'off')          # what the screen wants when nothing special is happening
RESUME = {'fx': 'idle'}
def set_fx(fx, color=None):
    if fx not in KEEP and fx not in LASTS: return
    testing = STATE['fx'].startswith('t_') and time.time() - STATE['since'] < LASTS[STATE['fx']]
    if fx in KEEP:
        RESUME['fx'] = fx
        if testing: return                        # a light test is not cut off by the plane screen or a quiet game
    if fx == 'alert':  # flight tracker alert: flashes for 8 seconds in the chosen color (red unless told otherwise)
        try: STATE['color'] = tuple(int(color[i:i + 2], 16) for i in (0, 2, 4)) if color and len(color) == 6 else RED
        except ValueError: STATE['color'] = RED
    STATE['since'] = time.time(); STATE['fx'] = fx
def stop_test():
    STATE['since'] = time.time(); STATE['fx'] = RESUME['fx']
def total(change=0):
    if change: CFG['total'] = max(1, min(120, int(CFG['total']) + change)); _save()
    return CFG['total']
def orange(n):
    global ORANGE
    CFG['orange'] = max(1, min(5, n)); ORANGE = ORANGES[CFG['orange'] - 1]; _save(); set_fx('t_orange')
def blue(n):
    global BLUE
    CFG['blue'] = max(1, min(5, n)); BLUE = BLUES[CFG['blue'] - 1]; _save(); set_fx('t_blue')
GLOWS = {1: .25, 2: .45, 3: .75}   # how bright the quiet glow is
def glow(n): CFG['glow'] = max(1, min(3, n)); _save(); stop_test()
def switch(on): CFG['on'] = bool(on); _save()
def night(on):
    if CFG['night'] != bool(on): CFG['night'] = bool(on); _save()
try:
    import power_watch as _POWER   # once the supply has dipped, the lights run dimmer to stay inside the 3 A budget
except Exception:
    _POWER = None
def places(n):
    """For each light on the strip: (row, place in the row), or None for the ones hidden inside the hole."""
    hidden = n - 2 * ROW
    if not 0 <= hidden <= 12: return [(0, i) for i in range(n)]    # not counted yet: treat it as one long row
    return [(0, i) for i in range(ROW)] + [None] * hidden + [(1, i) for i in range(ROW)]
def _dim(c, k): return tuple(max(0, min(255, int(v * k))) for v in c)
def colors(fx, age, t, n, alert=RED):
    if fx == 't_colors':                      # every light, hidden ones too: red, green, blue, white
        return [(RED, GREEN, (0, 0, 220), (150, 150, 150))[int(age / 2) % 4]] * n
    if fx == 't_ends':                        # first light green, last light red
        return [GREEN if i == 0 else RED if i == n - 1 else OFF for i in range(n)]
    out = []
    for p in places(n):
        if p is None: out.append(OFF); continue
        row, i = p
        if fx == 't_orange': c = ORANGE
        elif fx == 't_blue': c = BLUE
        elif fx == 't_both': c = ORANGE if (i * 6 // ROW) % 2 else BLUE
        elif fx == 't_rows': c = ORANGE if row == 0 else BLUE
        elif fx == 't_chase': c = ORANGE if (i - int(t * 12)) % ROW < 5 else _dim(BLUE, .2)
        elif fx == 'idle': c = _dim(BLUE if (i * 6 // ROW) % 2 else ORANGE, GLOWS.get(CFG['glow'], .45))   # steady: no breathing
        elif fx == 'horn': c = ORANGE if (i * 6 // ROW + int(t * 6) + row) % 2 else BLUE
        elif fx == 'win':   # wild orange/blue mix: random flicker, only the two team colors
            r = (math.sin((i + row * ROW) * 12.9898 + int(t * 14) * 78.233) * 43758.5453) % 1.0
            c = _dim(ORANGE if r > 0.5 else BLUE, 0.25 + 0.75 * ((r * 7) % 1.0))
        elif fx == 'opp': c = _dim(RED, max(0.05, 1 - age / 1.5) if age < 1.5 else 0.1)
        elif fx == 'pp': c = _dim(RED, 0.35 + 0.3 * math.sin(t * 3))
        elif fx == 'pk': c = _dim(BLUE, 0.35 + 0.3 * math.sin(t * 3))
        elif fx == 'alert':
            if alert == (0, 0, 0): c = ((255, 0, 0), (255, 200, 0), (0, 120, 255))[((i * 6 // ROW) + int(t * 6)) % 3]  # rainbow
            else: c = alert if int(t * 6) % 2 else _dim(alert, 0.15)
        elif fx == 'en': c = RED if int(t * 4) % 2 else OFF
        else: c = OFF
        out.append(c)
    return out
def frame(t):
    fx, age, n = STATE['fx'], t - STATE['since'], CFG['total']
    if fx in LASTS and age > LASTS[fx]: STATE['fx'] = fx = RESUME['fx']; STATE['since'] = t; age = 0
    test = fx.startswith('t_')
    cs = colors(fx, age, t, n, STATE['color']) if test or CFG['on'] else [OFF] * n
    b = BRIGHT
    if CFG['night'] and not test: b = int(b * .3)
    if _POWER:
        try: b = _POWER.led_cap(b)
        except Exception: pass
    return b'JL' + bytes([b]) + bytes(v for c in cs for v in c)
def ready():
    """True once the light program has been set up on this Pi."""
    return os.path.exists('/etc/systemd/system/jumbo-lights.service')
def _loop():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    while True:
        try:
            if ready(): s.sendto(frame(time.time()), ('127.0.0.1', PORT))
            else: time.sleep(2)
        except Exception: pass   # driver not running yet
        time.sleep(1 / 30)
def start(): threading.Thread(target=_loop, daemon=True).start()
