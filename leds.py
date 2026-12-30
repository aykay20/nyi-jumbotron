#!/usr/bin/env python3
# Kanner Kreations Jumbotron - light strip patterns (WS2812B on IO18).
# The strip goes around the box twice: ROW lights in the row by the screen, a few hidden inside the hole, ROW lights in the back row.
# This file only works out colors and hands them to lights_driver.py. Until the lights are set up, nothing happens.
import bisect, json, math, os, socket, threading, time
CONF = os.path.join(os.path.expanduser('~'), '.jumbotron-lights.json')   # outside the jumbotron folder, so updates keep it
ROW = 34; BRIGHT = 90; PORT = 8766
# LEDs show green much stronger than a screen does, so the screen's Islanders orange looks yellow here. These are mixed for the strip.
ORANGES = ((255, 70, 0), (255, 55, 0), (255, 42, 0), (255, 32, 0), (255, 22, 0)); ORANGE = ORANGES[2]
BLUES = ((0, 95, 180), (0, 70, 180), (0, 48, 180), (0, 28, 180), (0, 8, 180)); BLUE = BLUES[2]; RED = (220, 0, 0); WHITE = (255, 255, 255); GREEN = (0, 200, 0); YELLOW = (255, 150, 0); OFF = (0, 0, 0)
def _load():
    c = {'total': 70, 'on': True, 'night': False, 'orange': 3, 'blue': 3, 'glow': 2, 'late': 150, 'planes': 1}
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
LASTS = {'horn': 90, 'opp': 5.5, 'win': 240, 'alert': 8, 'pen': 5, 'fight': 7, 'end': 24, 'runway': 20, 'orbit': 60, 'song': 200, 'count': 12,
         'skyday': 24, 't_colors': 16, 't_ends': 300, 't_rows': 60, 't_chase': 30, 't_orange': 20, 't_blue': 20, 't_both': 30}
KEEP = ('idle', 'planes', 'sky', 'snow', 'pp', 'pk', 'en', 'last', 'off')  # what the screen wants when nothing special is happening
SOLID = ('alert', 'pen', 'fight', 'end', 'runway', 'orbit', 'song', 'count')   # these play to their own end; a KEEP pattern waits behind them
RESUME = {'fx': 'idle'}
try: SONG = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'song_hits.json')))   # the hits and the loudness of AK's hype song
except Exception: SONG = None
def _same_song():
    # the hits only fit the song they were taken from; with another song the lights just count down
    try: return os.path.getsize(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sounds', 'hype.mp3')) == SONG['size']
    except Exception: return False
def _busy(now):
    fx = STATE['fx']
    return (fx.startswith('t_') or fx in SOLID or STATE.get('demo')) and now - STATE['since'] < STATE.get('for', LASTS.get(fx, 0))
def set_fx(fx, color=None, then=None, pos=None, cd=None, team=None):
    """then = the quiet pattern to go to afterwards. pos = where the song is (seconds). cd = seconds until the countdown hits zero."""
    now = time.time()
    if then in KEEP: RESUME['fx'] = then
    if fx == 'opp': STATE['team'] = team
    if fx == 'songoff':
        if STATE['fx'] in ('song', 'count'): stop_test()
        return
    if fx == 'endoff':
        if STATE['fx'] == 'end': stop_test()
        return
    if fx not in KEEP and fx not in LASTS: return
    if fx in KEEP:
        RESUME['fx'] = fx
        if _busy(now): return                     # a light test or a one-time effect is not cut off by the plane screen or a quiet game
        if STATE['fx'] == fx: return              # already showing: don't start it over
    if fx == 'song' and not _same_song():
        if cd is None or cd > 11 or cd < -12: return
        fx = 'count'
    if fx in ('song', 'count'):
        fresh = STATE['fx'] != fx
        if fresh: STATE['zero'] = None
        if pos is not None: STATE['song0'] = now - pos + CFG['late'] / 1000.0      # the Bluetooth speaker plays a little behind
        if cd is not None: STATE['zero'] = now + cd + CFG['late'] / 1000.0
        if not fresh and _busy(now): return       # only a time correction
        if fx == 'song' and pos is None: return
    if fx == 'alert':  # flight tracker alert: a spinning beacon in the chosen color (red unless told otherwise)
        try: STATE['color'] = tuple(int(color[i:i + 2], 16) for i in (0, 2, 4)) if color and len(color) == 6 else RED
        except ValueError: STATE['color'] = RED
    STATE['since'] = now; STATE['demo'] = False; STATE['for'] = LASTS.get(fx, 0); STATE['fx'] = fx
def demo(fx):
    """Shows one effect for the control page, then goes back to whatever was on."""
    now = time.time(); STATE['zero'] = now + 10
    STATE['since'] = now; STATE['demo'] = True; STATE['for'] = {'pen': 5, 'opp': 5.5, 'fight': 7, 'count': 12, 'skyday': 24}.get(fx, 14); STATE['color'] = RED; STATE['team'] = 'BOS'; STATE['fx'] = fx
# each team's two colors, mixed for the strip (black can't be lit, so those teams get their second color or white)
TEAM = {'ANA': ((255, 50, 0), (220, 130, 30)), 'BOS': ((255, 125, 0), (50, 15, 0)), 'BUF': ((0, 25, 220), (255, 125, 0)), 'CAR': ((255, 0, 0), (170, 170, 170)),
        'CBJ': ((0, 20, 180), (255, 0, 0)), 'CGY': ((255, 0, 0), (255, 125, 0)), 'CHI': ((255, 0, 0), (170, 170, 170)), 'COL': ((170, 0, 25), (0, 45, 190)),
        'DAL': ((0, 190, 40), (170, 170, 170)), 'DET': ((255, 0, 0), (180, 180, 180)), 'EDM': ((255, 45, 0), (0, 20, 190)), 'FLA': ((255, 0, 0), (255, 125, 0)),
        'LAK': ((180, 180, 190), (45, 45, 60)), 'MIN': ((0, 130, 20), (230, 120, 30)), 'MTL': ((240, 0, 10), (0, 20, 200)), 'NJD': ((255, 0, 0), (180, 180, 180)),
        'NSH': ((255, 125, 0), (0, 20, 180)), 'NYR': ((0, 35, 230), (255, 0, 0)), 'OTT': ((255, 0, 0), (220, 130, 30)), 'PHI': ((255, 38, 0), (180, 180, 180)),
        'PIT': ((255, 135, 0), (170, 170, 170)), 'SEA': ((60, 200, 190), (0, 30, 150)), 'SJS': ((0, 160, 130), (255, 60, 0)), 'STL': ((0, 30, 220), (255, 135, 0)),
        'TBL': ((0, 30, 230), (180, 180, 180)), 'TOR': ((0, 25, 220), (180, 180, 180)), 'UTA': ((70, 170, 240), (170, 170, 170)), 'VAN': ((0, 30, 200), (0, 180, 40)),
        'VGK': ((225, 125, 25), (120, 120, 130)), 'WPG': ((0, 20, 170), (70, 140, 230)), 'WSH': ((255, 0, 0), (0, 20, 180))}
# the quiet light behind the plane screen: 1 warm white like a lamp, 2 moonlight, 3 night-sky blue, 4 none
PLANES = {1: (52, 26, 8), 2: (30, 32, 36), 3: (0, 14, 44), 4: (0, 0, 0)}
def planes(n): CFG['planes'] = max(1, min(4, n)); _save(); demo('planes')
def late(change): CFG['late'] = max(0, min(600, int(CFG['late']) + change)); _save()
def stop_test():
    STATE['since'] = time.time(); STATE['demo'] = False; STATE['fx'] = RESUME['fx']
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
# the sky over the Kosel right now: worked out from the sun's height there, so it is right every minute of the year and needs no internet
def sun_height(t, lat=31.7767, lon=35.2345):
    """How high the sun is in Jerusalem, in degrees (below 0 = it has set)."""
    d = t / 86400.0 - 10957.5; g = math.radians((357.529 + .98560028 * d) % 360); q = (280.459 + .98564736 * d) % 360
    l = math.radians(q + 1.915 * math.sin(g) + .020 * math.sin(2 * g)); e = math.radians(23.439 - 3.6e-7 * d)
    ra = math.atan2(math.cos(e) * math.sin(l), math.cos(l)); dec = math.asin(math.sin(e) * math.sin(l))
    h = math.radians((280.46061837 + 360.98564736629 * d + lon) % 360) - ra; la = math.radians(lat)
    return math.degrees(math.asin(math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(h)))
#      sun height: (near the horizon = bottom of the box, high in the sky = top of the box)
SKY = [(-16, (0, 13, 46), (0, 8, 36)), (-9, (34, 12, 48), (0, 14, 58)), (-4, (150, 38, 14), (26, 16, 66)), (0, (205, 58, 4), (110, 34, 40)),
       (5, (175, 82, 16), (105, 74, 48)), (14, (112, 92, 52), (54, 86, 108)), (35, (92, 98, 88), (34, 84, 140))]
def sky(h, i):
    """The color of place i when the sun is h degrees high."""
    up = min(i, ROW - 1 - i) / 16.0
    if h <= SKY[0][0]: a = b = SKY[0]; f = 0
    elif h >= SKY[-1][0]: a = b = SKY[-1]; f = 0
    else:
        k = max(n for n in range(len(SKY) - 1) if SKY[n][0] <= h); a, b = SKY[k], SKY[k + 1]; f = (h - a[0]) / (b[0] - a[0])
    lo = [x + (y - x) * f for x, y in zip(a[1], b[1])]; hi = [x + (y - x) * f for x, y in zip(a[2], b[2])]
    return tuple(x + (y - x) * up for x, y in zip(lo, hi))
def places(n):
    """For each light on the strip: (row, place in the row), or None for the ones hidden inside the hole."""
    hidden = n - 2 * ROW
    if not 0 <= hidden <= 12: return [(0, i) for i in range(n)]    # not counted yet: treat it as one long row
    return [(0, i) for i in range(ROW)] + [None] * hidden + [(1, i) for i in range(ROW)]
def _dim(c, k): return tuple(max(0.0, min(255.0, v * k)) for v in c)      # exact here; _true() rounds at the very end
def _rnd(i, step, seed=0): return (math.sin(i * 12.9898 + step * 78.233 + seed * 37.719) * 43758.5453) % 1.0
def _comet(i, head, tail, back=False):
    """How bright place i is for a light running around the box with a fading tail (0 to 1)."""
    d = (i - head if back else head - i) % ROW
    return (1 - d / tail) ** 2 if d < tail else 0.0
def _heart(t, rate=1.0):
    """lub-dub, rest: 0 to 1"""
    p = (t * rate) % 1.0
    b = lambda c, w: math.exp(-((p - c) / w) ** 2)
    return min(1.0, b(.12, .055) + .7 * b(.34, .06))
# Rule for every pattern: the whole box never flashes more than 3 times a second. Speed comes from lights that RUN, not from strobing.
def _party(row, i, t, wild):
    """The goal and win patterns: five looks, a new one every 2.4 seconds, everything in orange and blue."""
    step = int(t / 2.4); u = t % 2.4; way = 1 if step % 2 == 0 else -1; a, b = (ORANGE, BLUE) if row == step % 2 else (BLUE, ORANGE)
    look = step % 5; spin = ROW * (1.3 if wild else 1.1)
    if look == 0:      # the two rows race in opposite directions, three comets each
        d = way if row == 0 else -way
        k = max(_comet(i, d * t * spin + n * ROW / 3, 9, d < 0) for n in range(3)); c = _dim(a, k) if k > .12 else _dim(b, .16)      # never mixed: orange plus blue would look pink
    elif look == 1:    # solid blocks of orange and blue whirling around
        c = ORANGE if int((i + way * t * spin * .8 + row * 3) % ROW / (ROW / 6)) % 2 else BLUE
    elif look == 2:    # both sides shoot up from the bottom and crash at the top, over and over
        h = min(i, ROW - 1 - i) / 16.5; front = (u / .6) % 1.0 * 1.45; hit = int(t / .6) % 2; c1, c2 = (ORANGE, BLUE) if (hit + row) % 2 else (BLUE, ORANGE)
        d = front - h; c = _dim(c1, max(.12, 1 - d * 1.3)) if d >= 0 else _dim(c2, .22)
    elif look == 3:    # a storm of sparks
        r = _rnd(i + row * ROW, int(t * 12)); c = _dim(ORANGE if _rnd(i + row * ROW, int(t * 12), 1) > .5 else BLUE, .08 + .92 * r * r)
    else:              # a chase that keeps changing its mind: it turns around every 0.6 seconds
        saw = u % 1.2; x = saw if saw < .6 else 1.2 - saw; c = _dim(a, 1) if (i + x * spin * 1.4 * way + row * 2) % 5 < 2.4 else _dim(b, .3)
    if wild and look != 4 and _rnd(i + row * ROW, int(t * 10), 2) > .9: c = ORANGE if _rnd(i, int(t * 10), 3) > .5 else (60, 120, 255)      # sparkles on top
    return c
def _song(row, i, p, left):
    """Follows the hype song: the quiet parts glow, the loud parts run, and every hit moves the lights. left = seconds to zero."""
    h = SONG['hits']; n = bisect.bisect_right(h, p * 100) - 1; since = p - h[n] / 100.0 if n >= 0 else 9
    s = SONG['loud']; q = max(0.0, min(len(s) - 1.001, p * 10)); k = int(q); loud = ((ord(s[k]) - 48) * (1 - q + k) + (ord(s[min(k + 1, len(s) - 1)]) - 48) * (q - k)) / 63.0
    loud = max(0.0, (loud - .25) / .75); kick = math.exp(-since / .16)
    if -4 < DROP - p < 10: return _count(row, i, DROP - p, kick, n)            # always the beat drop, wherever the song was started
    # each hit pushes the blocks one step around the box; the louder the song, the brighter
    place = (i + (n + 1) * 3 * (1 if row == 0 else -1)) % ROW; c = ORANGE if int(place / (ROW / 6)) % 2 else BLUE
    return _dim(c, .10 + .42 * loud + .48 * loud * kick)
DROP = 128.05          # where the beat drops in AK's hype song
def _count(row, i, left, kick=0.0, n=0):
    """The last 10 seconds: orange climbs both sides and meets at the top at zero. Then it goes crazy."""
    if left <= 0: return _party(row, i, -left, True)
    h = min(i, ROW - 1 - i); level = (10 - left) / 10 * 17.5
    if h < level - 1: return _dim(ORANGE, .55 + .45 * kick)
    if h < level: return ORANGE
    return _dim(BLUE, .16 + .20 * kick)
def colors(fx, age, t, n, alert=RED, song=None, left=None, team=None):
    if fx == 't_colors':                      # every light, hidden ones too: red, green, blue, white
        return [(RED, GREEN, (0, 0, 220), (150, 150, 150))[int(age / 2) % 4]] * n
    if fx == 't_ends':                        # first light green, last light red
        return [GREEN if i == 0 else RED if i == n - 1 else OFF for i in range(n)]
    out = []
    for p in places(n):
        if p is None: out.append(OFF); continue
        row, i = p; i %= ROW
        if fx == 't_orange': c = ORANGE
        elif fx == 't_blue': c = BLUE
        elif fx == 't_both': c = ORANGE if (i * 6 // ROW) % 2 else BLUE
        elif fx == 't_rows': c = ORANGE if row == 0 else BLUE
        elif fx == 't_chase': c = ORANGE if (i - int(t * 12)) % ROW < 5 else _dim(BLUE, .2)
        elif fx == 'idle': c = _dim(BLUE if (i * 6 // ROW) % 2 else ORANGE, GLOWS.get(CFG['glow'], .45))   # steady: no breathing
        elif fx == 'horn': c = _party(row, i, age, False)
        elif fx == 'win': c = _party(row, i, age, True)
        elif fx == 'sky': c = sky(sun_height(time.time()), i)
        elif fx == 'skyday': c = sky(sun_height(1798182000 + age * 3600), i)            # a whole day in 24 seconds, from the light page
        elif fx == 'snow':                                                       # the first snow: icy white, with soft flakes drifting down both sides
            h = min(i, ROW - 1 - i) / 16.5; q = sum(max(0.0, 1 - abs(((age * .11 * (1 + .3 * n) + n * .37 + row * .19) % 1.25) - (1 - h) - .05) / .13) for n in range(3)); c = _dim((176, 208, 255), .30 + .62 * min(1.0, q))
        elif fx == 'planes': c = PLANES.get(CFG['planes'], PLANES[1])
        elif fx == 'opp':                                                        # their goal: their two colors trade places, then fade to dark
            two = TEAM.get(team) or (RED, (90, 0, 0)); c = _dim(two[(i * 6 // ROW + int(min(age, 2.9) / .5)) % 2], 1 if age < 3 else max(0.0, 1 - (age - 3) / 2.2))
        elif fx == 'end':                                                        # the period is over: old theater bulbs marching around the sign
            c = (255, 95, 20) if (i + int(age * 4) + row) % 3 == 0 else (40, 13, 2)
        elif fx in ('pp', 'pk'):                                                 # pressure: a red pulse with two red lights circling
            c = _dim(RED, min(1.0, .16 + .12 * math.sin(age * 2.6) + max(_comet(i, age * 11, 8), _comet(i, age * 11 + ROW / 2, 8))))
        elif fx == 'en':                                                         # empty net: the same, faster and tighter
            c = _dim(RED, min(1.0, .05 + max(_comet(i, age * 34 + m * ROW / 3, 5) for m in range(3))))
        elif fx == 'last': c = _dim(RED, .10 + .90 * _heart(age))                # last minute of a close game: a heartbeat
        elif fx == 'pen':                                                        # a yellow chaser running around the box
            c = _dim(YELLOW, max(.03, _comet(i, age * 36, 11), _comet(i, age * 36 + ROW / 2, 11)))
        elif fx == 'fight': c = RED if ((i < ROW // 2) == (int(age / .5) % 2 == 0)) else (190, 190, 190)
        elif fx == 'alert':                                                      # a beacon: two beams spinning
            a = _hue(i / ROW + age * .4) if alert == (0, 0, 0) else alert
            c = _dim(a, min(1.0, .06 + max(_comet(i, age * ROW * .9, 9), _comet(i, age * ROW * .9 + ROW / 2, 9))))
        elif fx == 'runway':                                                     # landing: runway lights rushing toward you, up both sides
            h = min(i, ROW - 1 - i); d = (age * 26 - h) % 8.5; c = _dim(WHITE, .85 * max(0, 1 - d / 3) if d < 3 else (.12 if h % 3 == 0 else 0))
        elif fx == 'orbit': c = _dim(WHITE, _comet(i, age * 6.5, 6) * (1 if row == 0 else .35))
        elif fx == 'song' and SONG and song is not None: c = _song(row, i, song, left)
        elif fx in ('count', 'song'): c = _count(row, i, 10 - age if left is None else left, max(0, 1 - ((-(left if left is not None else 10 - age)) % 1.0) * 4))
        else: c = OFF
        out.append(c)
    return out
def _hue(h):
    k = lambda o: max(0.0, min(1.0, abs((h + o) % 1.0 * 6 - 3) - 1)); return (int(255 * k(0)), int(150 * k(2 / 3)), int(220 * k(1 / 3)))
def frame(t):
    fx, age, n = STATE['fx'], t - STATE['since'], CFG['total']
    if (fx in LASTS or STATE.get('demo')) and age > STATE.get('for', LASTS.get(fx, 0)): stop_test(); fx = STATE['fx']; age = 0
    if fx == 'song' and SONG and t - STATE.get('song0', t) > SONG['len'] + 5: stop_test(); fx = STATE['fx']; age = 0
    test = fx.startswith('t_') or STATE.get('demo')
    zero = STATE.get('zero'); left = zero - t if fx in ('song', 'count') and zero else None
    cs = colors(fx, age, t, n, STATE['color'], t - STATE.get('song0', t) if fx == 'song' else None, left, STATE.get('team')) if test or CFG['on'] else [OFF] * n
    b = BRIGHT
    if CFG['night'] and not test: b = int(b * .3)
    if _POWER:
        try: b = _POWER.led_cap(b)
        except Exception: pass
    k = b / 255.0; ma = sum(v for c in cs for v in c) / 255.0 * 20.0 * k
    if ma > 770: k *= 770 / ma                     # the light program's own limit is 800 mA; staying under it keeps the colors exact
    return b'JL' + b'\xff' + bytes(v for c in cs for v in _true(c, k))
def _true(c, k):
    """One light at brightness k, keeping its color. Dim orange used to turn red: its little bit of green got rounded away. So the light
    settles on the nearest brightness where the mix is still right."""
    f = [v * k for v in c]; mid = sorted(f)[1]
    if 0 < mid < 6:
        m = max(1, round(mid))
        if mid < .3: return (0, 0, 0)
        f = [v * m / mid for v in f]
    return tuple(max(0, min(255, int(round(v)))) for v in f)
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
