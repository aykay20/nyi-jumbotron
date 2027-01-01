#!/usr/bin/env python3
# Kanner Kreations Jumbotron helper (version 3)
#  - shows the screen files to the browser
#  - fetches NHL data, logos, photos and goal-replay data for it
#  - lets you update the jumbotron from any computer on your Wi-Fi: http://<pi address>:8765/update
import math, datetime, http.server, socketserver, urllib.request, urllib.parse, urllib.error, os, time, threading, json, socket, zipfile, io, shutil, tempfile, sys
HERE = os.path.dirname(os.path.abspath(__file__))
NHL = os.environ.get('JUMBO_NHL', 'https://api-web.nhle.com/v1/')
IMG_HOSTS = ('assets.nhle.com',)
PPT_HOSTS = ('wsr.nhle.com',)
CACHE = {}; LOCK = threading.Lock()

_POOL = None
def _get(url, h, deadline):
    # one request with a HARD time limit: DNS, connect and the whole download together (a stuck request froze the screen on Dec 19)
    global _POOL
    import concurrent.futures
    if _POOL is None: _POOL = concurrent.futures.ThreadPoolExecutor(max_workers=16)
    def go():
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=8) as r:
            return r.read(), r.headers.get('Content-Type', 'application/octet-stream')
    fut = _POOL.submit(go)
    try: return fut.result(timeout=deadline)
    except concurrent.futures.TimeoutError: raise TimeoutError('timed out after %d s' % deadline)

def fetch(url, ttl, referer=None, deadline=12, stale=0):
    now = time.time()
    with LOCK:
        hit = CACHE.get(url)
        if hit and now - hit[0] < ttl: return hit[1], hit[2]
    h = {'User-Agent': 'Mozilla/5.0 (KannerKreationsJumbotron/3)'}
    if referer: h['Referer'] = referer; h['Origin'] = referer.rstrip('/')
    try: body, ctype = _get(url, h, deadline)
    except Exception:
        if hit and stale and now - hit[0] < stale: return hit[1], hit[2]  # NHL hiccup: hand back the last answer instead of nothing
        raise
    with LOCK:
        CACHE[url] = (now, body, ctype)
        if len(CACHE) > 400:
            for k in sorted(CACHE, key=lambda k: CACHE[k][0])[:100]: CACHE.pop(k, None)
    return body, ctype

# ---- facts for the pregame slides: every Islander's career, and every Islanders win since 1972. Collected slowly in the background,
# kept in the home folder, so an update doesn't lose them. Players are refreshed twice a day; a finished season never changes
EXTRAS_FILE = os.path.join(os.path.expanduser('~'), '.jumbotron-extras.json')
EXTRAS = {'data': None, 'busy': False, 'try': 0}
def _dn(v): return v.get('default', '') if isinstance(v, dict) else (v or '')
def _nhl(path): return json.loads(_get(NHL + path, {'User-Agent': 'Mozilla/5.0 (KannerKreationsJumbotron/3)'}, 25)[0])
def extras_season(season):
    y0 = int(season[:4]); wins = []
    for g in _nhl('club-schedule-season/NYI/' + season).get('games', []):
        a, h = g.get('awayTeam') or {}, g.get('homeTeam') or {}
        if g.get('gameType') not in (2, 3) or g.get('gameState') not in ('OFF', 'FINAL') or a.get('score') is None or h.get('score') is None: continue
        me, op = (a, h) if a.get('abbrev') == 'NYI' else (h, a)
        if me.get('abbrev') != 'NYI' or me['score'] <= op['score']: continue
        wins.append([str(g.get('gameDate') or '')[:10], op.get('abbrev', ''), _dn(op.get('commonName')) or _dn(op.get('placeName')), 1 if me is h else 0, me['score'], op['score'], (g.get('gameOutcome') or {}).get('lastPeriodType', 'REG'), g['gameType'], _dn(h.get('placeName'))])
    return wins
def extras_player(p):
    L = _nhl('player/%s/landing' % p['id']); c = (L.get('careerTotals') or {}).get('regularSeason') or {}; d = L.get('draftDetails') or {}
    n = ((L.get('featuredStats') or {}).get('regularSeason') or {}).get('subSeason') or {}
    keep = ('gamesPlayed', 'goals', 'assists', 'points', 'plusMinus', 'wins', 'losses', 'otLosses', 'shutouts', 'savePctg', 'goalsAgainstAvg')
    l5 = [x for x in (L.get('last5Games') or [])]
    return {'id': p['id'], 'first': _dn(p.get('firstName')), 'last': _dn(p.get('lastName')), 'num': p.get('sweaterNumber'), 'pos': p.get('positionCode'), 'photo': p.get('headshot'), 'hero': L.get('heroImage'),
        'born': p.get('birthDate'), 'city': _dn(p.get('birthCity')), 'prov': _dn(p.get('birthStateProvince')), 'country': p.get('birthCountry'), 'h': p.get('heightInInches'), 'w': p.get('weightInPounds'),
        'draft': {'y': d.get('year'), 'team': d.get('teamAbbrev'), 'r': d.get('round'), 'n': d.get('overallPick')} if d.get('year') else None,
        'career': {k: c.get(k) for k in keep if c.get(k) is not None}, 'season': {k: n.get(k) for k in keep if n.get(k) is not None},
        'l5': [sum(x.get(k) or 0 for x in l5) for k in ('goals', 'assists')] if l5 and p.get('positionCode') != 'G' else None}
def extras_build():
    try:
        d = EXTRAS['data'] or {}; now = time.time()
        def save():
            d['at'] = d.get('at', 0); EXTRAS['data'] = d; t = EXTRAS_FILE + '.tmp'
            with open(t, 'w') as f: json.dump(d, f)
            os.replace(t, EXTRAS_FILE)
        if now - d.get('at', 0) > 12 * 3600:
            R = _nhl('roster/NYI/current'); old = {p['id']: p for p in d.get('players', [])}; out = []
            for p in (R.get('forwards') or []) + (R.get('defensemen') or []) + (R.get('goalies') or []):
                try: out.append(extras_player(p))
                except Exception:
                    if p.get('id') in old: out.append(old[p['id']])
                time.sleep(.4)
            if len(out) >= 10: d['players'] = out; d['at'] = now; save()
        W = d.setdefault('wins', {}); lt = time.localtime(now); cur = lt.tm_year if lt.tm_mon >= 9 else lt.tm_year - 1
        for y in range(1972, cur):          # not the season going on now
            k = '%d%d' % (y, y + 1)
            if k in W or y == 2004: continue
            try: W[k] = extras_season(k)
            except Exception: pass
            if y % 5 == 0: save()
            time.sleep(1.5)
        save()
    except Exception as e: problem('pregame facts: %s' % str(e)[:80])
    finally: EXTRAS['busy'] = False
def extras_get(day=None):
    if EXTRAS['data'] is None:
        try: EXTRAS['data'] = json.load(open(EXTRAS_FILE))
        except Exception: EXTRAS['data'] = {}
    d = EXTRAS['data']; now = time.time(); need = now - d.get('at', 0) > 12 * 3600 or len(d.get('wins', {})) < 50
    if need and not EXTRAS['busy'] and now - EXTRAS['try'] > 1800 and os.environ.get('JUMBO_NO_EXTRAS') != '1':
        EXTRAS.update(busy=True, **{'try': now}); threading.Thread(target=extras_build, daemon=True).start()
    day = day or time.strftime('%m-%d', time.localtime(now))
    return {'players': d.get('players', []), 'day': day, 'wins': [w for k in sorted(d.get('wins', {})) for w in d['wins'][k] if w[0][5:] == day]}

BC_ACCT = '6415718365001'
BC_CONFIGS = ['https://players.brightcove.net/6415718365001/EXtG1xJ7H_default/config.json',
              'https://players.brightcove.net/6415718365001/default_default/config.json']
BC_KEY = {'k': None, 't': 0}
def bc_key():
    if BC_KEY['k'] and time.time() - BC_KEY['t'] < 6 * 3600: return BC_KEY['k']
    for u in BC_CONFIGS:
        try:
            body, _ = fetch(u, 3600)
            k = json.loads(body).get('video_cloud', {}).get('policy_key')
            if k: BC_KEY.update(k=k, t=time.time()); return k
        except Exception: pass
    raise ValueError('no video key')
def clip_info(vid):
    """Direct MP4 + exact length for one NHL clip (no player, no ads)."""
    url = 'https://edge.api.brightcove.com/playback/v1/accounts/%s/videos/%s' % (BC_ACCT, vid)
    with LOCK:
        hit = CACHE.get(url)
        if hit and time.time() - hit[0] < 6 * 3600: return hit[1]
    req = urllib.request.Request(url, headers={'Accept': 'application/json;pk=' + bc_key(), 'User-Agent': 'Mozilla/5.0', 'Origin': 'https://www.nhl.com', 'Referer': 'https://www.nhl.com/'})
    with urllib.request.urlopen(req, timeout=12) as r: j = json.loads(r.read())
    mp4 = [x for x in j.get('sources', []) if (x.get('container') == 'MP4' or str(x.get('src', '')).split('?')[0].endswith('.mp4')) and str(x.get('src', '')).startswith('https')]
    if not mp4: raise ValueError('no mp4 for this clip')
    # the screen is 1024x600: a ~540p copy looks the same there and is half the work for the Pi to play smoothly
    best = sorted(mp4, key=lambda x: (abs((x.get('height') or 720) - 540), -(x.get('height') or 0)))[0]
    out = json.dumps({'mp4': best['src'], 'seconds': (j.get('duration') or 0) / 1000.0}).encode()
    with LOCK: CACHE[url] = (time.time(), out, 'application/json')
    return out

CLIP_DIR = os.path.join(HERE, 'clip_cache')  # goal videos saved on the Pi first, so Wi-Fi hiccups don't make them stutter
VSTAT = {}
def clip_local(vid, src):
    os.makedirs(CLIP_DIR, exist_ok=True)
    path = os.path.join(CLIP_DIR, vid + '.mp4')
    if os.path.isfile(path) and os.path.getsize(path) > 10000: return path
    req = urllib.request.Request(src, headers={'User-Agent': 'Mozilla/5.0', 'Referer': 'https://www.nhl.com/'})
    with urllib.request.urlopen(req, timeout=25) as r, open(path + '.part', 'wb') as f:
        got = 0
        while True:
            b = r.read(262144)
            if not b: break
            got += len(b)
            if got > 80 * 1024 * 1024: raise ValueError('clip too big')
            f.write(b)
    os.replace(path + '.part', path)
    old = sorted((os.path.join(CLIP_DIR, n) for n in os.listdir(CLIP_DIR) if n.endswith('.mp4')), key=os.path.getmtime)
    for o in old[:-15]:
        try: os.remove(o)
        except Exception: pass
    return path

# ---------- flight tracker data (shown when there is no game) ----------
# Live planes: adsb.fi open data (personal, non-commercial use; at most 1 request a second; the screen credits adsb.fi).
# Plane and route facts: adsbdb.com. Airline logos: Soaring Symbols on the jsDelivr CDN, saved on the Pi after the first download.
ADSBFI = os.environ.get('JUMBO_ADSBFI', 'https://opendata.adsb.fi/api/')
ADSBDB = os.environ.get('JUMBO_ADSBDB', 'https://api.adsbdb.com/v0/')
LOGO_CDN = os.environ.get('JUMBO_LOGOS', 'https://cdn.jsdelivr.net/npm/soaring-symbols@0.6.6/dist/airlines/')
PHOTO_HOSTS = tuple(os.environ.get('JUMBO_PHOTO_HOSTS', 'airport-data.com').split(','))
LOGO_DIR = os.path.join(HERE, 'tracker_cache', 'logos')
AIR = {'fi_next': 0.0, 'fi_pause': 0.0, 'db_next': 0.0, 'db_pause': 0.0, 'ps_next': 0.0, 'ps_pause': 0.0, 'geo_next': 0.0, 'geo_pause': 0.0, 'sky_next': 0.0, 'sky_pause': 0.0, 'vrs_next': 0.0, 'vrs_pause': 0.0, 'lol_next': 0.0, 'lol_pause': 0.0}
ADSBLOL = os.environ.get('JUMBO_ADSBLOL', 'https://api.adsb.lol/')   # only asked when adsb.fi does not answer (Open Database License)
# Plane photos: Planespotters.net public photo API (photographer named on screen, photo links to its page, picture loaded straight from Planespotters by the screen)
PLANESPOTTERS = os.environ.get('JUMBO_PS', 'https://api.planespotters.net/pub/photos/hex/')
PS_AGENT = 'KannerKreationsJumbotron/5 (home flight display; +https://api.github.com/repositories/1501117726)'
AIR_LOCK = threading.Lock()

def _air_get(url, kind, gap, agent=None):
    """One request to adsb.fi or adsbdb, spaced at least `gap` seconds apart per service."""
    with AIR_LOCK:
        now = time.time()
        if now < AIR[kind + '_pause']: raise ValueError('waiting, the service asked us to slow down')
        wait = max(0.0, AIR[kind + '_next'] - now)
        AIR[kind + '_next'] = now + wait + gap
    if wait: time.sleep(wait)
    req = urllib.request.Request(url, headers={'User-Agent': agent or 'KannerKreationsJumbotron/4 (home flight tracker)'})
    try:
        with urllib.request.urlopen(req, timeout=6 if kind in ('fi', 'lol') else 12) as r: out = r.status, r.read()
        AIR[kind + '_no'] = 0
        return out
    except urllib.error.HTTPError as e:
        if e.code == 429:
            with AIR_LOCK:   # a short rest first, longer only when it keeps saying no
                AIR[kind + '_no'] = AIR.get(kind + '_no', 0) + 1; AIR[kind + '_pause'] = time.time() + min(120, 6 * 2 ** AIR[kind + '_no'])
        return e.code, e.read() or b''

# every plane the plane screens see is remembered for 3 hours, so a flight followed later already has its path
SEEN_AIR = {}; SEEN_LOCK = threading.Lock(); SEEN_AT = [0.0]
def seen_air(body):
    now = time.time()
    try: L = json.loads(body); L = L.get('ac') or L.get('aircraft') or []
    except Exception: return
    with SEEN_LOCK:
        for a in L:
            h = str(a.get('hex') or '').lower().lstrip('~'); la, lo = a.get('lat'), a.get('lon')
            if not h or la is None or lo is None or (a.get('seen_pos') or 0) > 30: continue
            p = SEEN_AIR.setdefault(h, []); g = 1 if a.get('alt_baro') == 'ground' else 0
            if p and now - p[-1][0] < 12: continue
            if p and g and p[-1][3]: p[-1][0] = now; continue
            p.append([now, round(la, 3), round(lo, 3), g])
            if len(p) > 500: del p[1:-1:2]
        if now - SEEN_AT[0] > 300:
            SEEN_AT[0] = now
            for h in [h for h, p in SEEN_AIR.items() if now - p[-1][0] > 3 * 3600]: del SEEN_AIR[h]
            if len(SEEN_AIR) > 3000:
                for h in sorted(SEEN_AIR, key=lambda h: SEEN_AIR[h][-1][0])[:len(SEEN_AIR) - 3000]: del SEEN_AIR[h]
def air_near(q):
    lat = max(-85.0, min(85.0, float(q.get('lat', ['0'])[0])))
    lon = ((float(q.get('lon', ['0'])[0]) + 180) % 360) - 180
    dist = max(1, min(250, int(float(q.get('dist', ['25'])[0]))))
    url = ADSBFI + 'v3/lat/%.2f/lon/%.2f/dist/%d' % (lat, lon, dist)
    with LOCK:
        hit = CACHE.get(url)
        if hit and time.time() - hit[0] < 4: return hit[1]
    try:
        code, body = _air_get(url, 'fi', 1.3)
    except Exception:
        if hit: return hit[1]
        raise
    if code != 200:
        if hit: return hit[1]
        raise ValueError('adsb.fi answered %s' % code)
    seen_air(body)
    with LOCK: CACHE[url] = (time.time(), body, 'application/json')
    return body

def air_info(q):
    hexid = ''.join(c for c in q.get('hex', [''])[0].lower() if c in '0123456789abcdef')[:6]
    cs = ''.join(c for c in q.get('cs', [''])[0].upper() if c.isalnum())[:8]
    if len(hexid) != 6: raise ValueError('bad plane code')
    key = 'info:' + hexid + ':' + cs
    with LOCK:
        hit = CACHE.get(key)
        if hit and time.time() - hit[0] < 6 * 3600: return hit[1]
    out = {'aircraft': None, 'flightroute': None}
    code, body = _air_get(ADSBDB + 'aircraft/' + hexid + (('?callsign=' + cs) if len(cs) >= 3 else ''), 'db', 1.0)
    if code == 200:
        r = json.loads(body).get('response') or {}
        if isinstance(r, dict): out['aircraft'] = r.get('aircraft'); out['flightroute'] = r.get('flightroute')
    elif code != 404: raise ValueError('adsbdb answered %s' % code)
    if out['flightroute'] is None and len(cs) >= 3 and code == 404:
        c2, b2 = _air_get(ADSBDB + 'callsign/' + cs, 'db', 1.0)
        if c2 == 200:
            r = json.loads(b2).get('response') or {}
            if isinstance(r, dict): out['flightroute'] = r.get('flightroute')
    out['ps'] = None
    try:
        c3, b3 = _air_get(PLANESPOTTERS + hexid.upper(), 'ps', 1.0, PS_AGENT)
        if c3 == 200:
            ph = (json.loads(b3).get('photos') or [None])[0]
            if ph:
                th = ph.get('thumbnail_large') or ph.get('thumbnail') or {}
                if th.get('src') and ph.get('link'):
                    out['ps'] = {'src': th['src'], 'w': (th.get('size') or {}).get('width'), 'h': (th.get('size') or {}).get('height'), 'link': ph['link'], 'by': ph.get('photographer') or ''}
    except Exception:
        pass
    body = json.dumps(out).encode()
    with LOCK: CACHE[key] = (time.time(), body, 'application/json')
    return body


# ---------- sharper map for the house: USGS aerial photos (public domain, 1 m, United States), saved on the Pi after the first download ----------
USGS_TILES = {'photo': 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/%d/%d/%d',
              'roads': 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryTopo/MapServer/tile/%d/%d/%d'}
TILE_DIR = os.path.join(HERE, 'tracker_cache', 'tiles')
def air_tile(q):
    kind = q.get('k', ['photo'])[0]
    if kind not in USGS_TILES: raise PermissionError
    z, x, y = (int(q.get(n, ['0'])[0]) for n in ('z', 'x', 'y'))
    if not (0 <= z <= 19 and 0 <= x < 2 ** z and 0 <= y < 2 ** z): raise ValueError('bad tile')
    path = os.path.join(TILE_DIR, kind, str(z), str(x), '%d.jpg' % y)
    try:
        with open(path, 'rb') as f: return f.read(), 'image/jpeg'
    except OSError: pass
    req = urllib.request.Request(USGS_TILES[kind] % (z, y, x), headers={'User-Agent': 'KannerKreationsJumbotron/5 (home flight display)'})
    with urllib.request.urlopen(req, timeout=15) as r: body = r.read(); ct = r.headers.get('Content-Type', 'image/jpeg')
    if not ct.startswith('image/') or len(body) < 200: raise ValueError('no picture here')
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f: f.write(body)
    except OSError: pass
    return body, ct

# ---------- find an address (OpenStreetMap Nominatim: one search at a time, at most 1 a second, no typing-as-you-go, results kept) ----------
GEO_CACHE = {}
def air_geo(q):
    text = ' '.join(q.get('q', [''])[0].split())[:120]
    if len(text) < 3: raise ValueError('type more of the address')
    key = text.lower()
    if key in GEO_CACHE: return GEO_CACHE[key]
    url = 'https://nominatim.openstreetmap.org/search?format=jsonv2&limit=1&countrycodes=us&q=' + urllib.parse.quote(text)
    code, body = _air_get(url, 'geo', 1.1, 'KannerKreationsJumbotron/5 (home flight display; finds the house once)')
    if code != 200: raise ValueError('address search answered %s' % code)
    res = json.loads(body)
    out = json.dumps({'found': bool(res), 'lat': float(res[0]['lat']) if res else None, 'lon': float(res[0]['lon']) if res else None,
                      'name': res[0].get('display_name', '') if res else ''}).encode()
    GEO_CACHE[key] = out
    return out

PHOTO_TAILS = {}  # picture fingerprint -> the planes it was sent for
def air_photo(q):
    u = q.get('u', [''])[0]; h = (urllib.parse.urlparse(u).hostname or '').lower()
    if urllib.parse.urlparse(u).scheme not in ('http', 'https') or not any(h == d or h.endswith('.' + d) for d in PHOTO_HOSTS): raise PermissionError
    body, ct = fetch(u, 86400)
    if not ct.lower().startswith('image/') or len(body) < 2000: raise ValueError('not a photo')
    # the same picture for two different planes is a stand-in picture, not a photo of this plane: show the drawn plane instead
    tail = (q.get('t', [''])[0] or u).upper()[:40]
    import hashlib
    key = hashlib.sha1(body).hexdigest()
    with LOCK:
        seen = PHOTO_TAILS.setdefault(key, set()); seen.add(tail)
        if len(PHOTO_TAILS) > 3000: PHOTO_TAILS.clear()
        if len(seen) > 1: raise ValueError('same picture for different planes')
    return body, ct

ISS_TLE_URL = os.environ.get('JUMBO_ISS_TLE_URL', 'https://celestrak.org/NORAD/elements/gp.php?CATNR=25544&FORMAT=TLE')
def iss_tle():
    # the ISS's current orbit (two-line elements) from CelesTrak, refreshed every 6 hours; a copy on the Pi covers internet hiccups
    keep = os.path.join(HERE, 'iss_tle.txt')
    try:
        body, _ = fetch(ISS_TLE_URL, 6 * 3600, deadline=15)
        t = body.decode('utf-8', 'replace').strip()
        if '1 25544' in t and '2 25544' in t:
            try: open(keep, 'w').write(t)
            except Exception: pass
            return t
    except Exception as e: problem('ISS orbit download failed: %s' % net_reason(e))
    if os.path.isfile(keep): return open(keep).read()
    raise Exception('no ISS orbit yet')

def air_logo(q):
    slug = q.get('slug', [''])[0]; kind = q.get('v', ['logo'])[0]
    if not slug or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789-' for c in slug) or kind not in ('logo', 'logo-dark', 'icon', 'icon-dark'): raise PermissionError
    path = os.path.join(LOGO_DIR, slug + '__' + kind + '.svg')
    if os.path.isfile(path):
        with open(path, 'rb') as f: return f.read()
    body, ct = fetch(LOGO_CDN + slug + '/' + kind + '.svg', 3600)
    if not body.lstrip()[:200].lower().startswith((b'<svg', b'<?xml')): raise ValueError('not a logo')
    os.makedirs(LOGO_DIR, exist_ok=True)
    with open(path + '.tmp', 'wb') as f: f.write(body)
    os.replace(path + '.tmp', path)
    return body

# Team plane: NHL Flights (nhlflights.ca), which matches ADS-B flights to the NHL schedule by software
# (it says matches are sometimes wrong). Open Database License; credit "NHL Flights, from airplanes.live and adsb.lol data".
TEAMS = os.environ.get('JUMBO_TEAMS', 'https://nhlflights.ca/api/v1/')
# Logbook: FlightAware AeroAPI with the owner's own key (Personal tier: $5 of free lookups a month, personal use only).
AEROAPI = os.environ.get('JUMBO_AEROAPI', 'https://aeroapi.flightaware.com/aeroapi/')
KEYS_FILE = os.path.join(os.path.expanduser('~'), '.jumbotron-keys.json')  # outside the program folder: updates never erase it
LOG_MONTH_LIMIT = 900  # stay under the 1,000 lookups that $5 buys at $0.005 each

def _keys():
    try:
        with open(KEYS_FILE) as f: return json.load(f)
    except Exception:
        try:   # the file is damaged: the copy from last time
            with open(KEYS_FILE + '.bak') as f: return json.load(f)
        except Exception: return {}

def _save_keys(k):
    tmp = KEYS_FILE + '.tmp'
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as f: json.dump(k, f); f.flush(); os.fsync(f.fileno())
    try:
        json.load(open(KEYS_FILE)); os.replace(KEYS_FILE, KEYS_FILE + '.bak')
    except Exception: pass
    os.replace(tmp, KEYS_FILE)

def _code(a):
    """An airport given as text or as {iata, icao, ...}: returns (code shown, city or name)."""
    if isinstance(a, str): return a.strip().upper()[:4], ''
    if isinstance(a, dict):
        c = a.get('iata') or a.get('code_iata') or a.get('iata_code') or a.get('icao') or a.get('code_icao') or a.get('code') or ''
        return str(c).upper()[:4], str(a.get('city') or a.get('municipality') or a.get('name') or '')[:40]
    return '', ''

def _plain(d, *names):
    for n in names:
        v = d.get(n) if isinstance(d, dict) else None
        if v not in (None, ''): return v
    return None

def air_team(q):
    tri = ''.join(c for c in q.get('t', ['NYI'])[0].upper() if c.isalpha())[:3] or 'NYI'
    url = TEAMS + 'teams/%s/flights?limit=12' % tri
    with LOCK:
        hit = CACHE.get('team:' + tri)
        if hit and time.time() - hit[0] < 600: return hit[1]
    body, ct = fetch(url, 60)
    raw = json.loads(body)
    rows = raw if isinstance(raw, list) else (raw.get('flights') or raw.get('data') or []) if isinstance(raw, dict) else []
    out = []
    for r in rows[:12]:
        if not isinstance(r, dict) or r.get('positioning') is True: continue
        o, oc = _code(r.get('origin')); d, dc = _code(r.get('destination'))
        out.append({'cs': str(_plain(r, 'callsign') or '').strip()[:8], 'reg': str(_plain(r, 'registration') or '')[:10],
                    'hex': str(_plain(r, 'hex') or '').lower()[:6], 'type': str(_plain(r, 'type') or '')[:6],
                    'op': str(_plain(r, 'operator') or '')[:40], 'from': o, 'fromCity': oc, 'to': d, 'toCity': dc,
                    'dep': _plain(r, 'departed', 'firstSeen'), 'arr': _plain(r, 'arrived', 'lastSeen'),
                    'status': str(_plain(r, 'status') or '')[:12], 'match': str(_plain(r, 'match') or '')[:20]})
    data = json.dumps({'team': tri, 'flights': out}).encode()
    with LOCK: CACHE['team:' + tri] = (time.time(), data, 'application/json')
    return data

def air_hex(q):
    hexid = ''.join(c for c in q.get('hex', [''])[0].lower() if c in '0123456789abcdef')[:6]
    if len(hexid) != 6: raise ValueError('bad plane code')
    key = 'hex:' + hexid
    with LOCK:
        hit = CACHE.get(key)
        if hit and time.time() - hit[0] < 20: return hit[1]
    code, body = _air_get(ADSBFI + 'v2/hex/' + hexid, 'fi', 1.1)
    if code != 200: raise ValueError('adsb.fi answered %s' % code)
    with LOCK: CACHE[key] = (time.time(), body, 'application/json')
    return body

def air_reg(q):
    """Where a tail number (like N12345) is right now, from adsb.fi. Empty when it is not flying or not shown."""
    reg = ''.join(c for c in q.get('r', [''])[0].upper() if c.isalnum() or c == '-')[:10]
    if len(reg) < 2: raise ValueError('bad tail number')
    key = 'reg:' + reg
    with LOCK:
        hit = CACHE.get(key)
        if hit and time.time() - hit[0] < 20: return hit[1]
    code, body = _air_get(ADSBFI + 'v2/registration/' + reg, 'fi', 1.1)
    if code != 200: raise ValueError('adsb.fi answered %s' % code)
    with LOCK: CACHE[key] = (time.time(), body, 'application/json')
    return body

def air_log(q):
    """The plane's last flights from FlightAware, by tail number (or callsign when the tail is unknown)."""
    reg = ''.join(c for c in q.get('reg', [''])[0].upper() if c.isalnum() or c == '-')[:10]
    cs = ''.join(c for c in q.get('cs', [''])[0].upper() if c.isalnum())[:8]
    k = _keys()
    if not k.get('aeroapi'): return json.dumps({'nokey': True}).encode()
    ident, kind = (reg, 'registration') if reg else (cs, 'designator')
    if not ident: return json.dumps({'flights': []}).encode()
    ck = 'log:' + ident
    with LOCK:
        hit = CACHE.get(ck)
        if hit and time.time() - hit[0] < 1800: return hit[1]
    month = time.strftime('%Y-%m')
    if k.get('month') != month: k['month'], k['used'] = month, 0
    if k.get('used', 0) >= LOG_MONTH_LIMIT: return json.dumps({'limit': True}).encode()
    k['used'] = k.get('used', 0) + 1; _save_keys(k)
    url = AEROAPI + 'flights/' + urllib.parse.quote(ident) + '?ident_type=' + kind
    req = urllib.request.Request(url, headers={'x-apikey': k['aeroapi'], 'Accept': 'application/json', 'User-Agent': 'KannerKreationsJumbotron/4'})
    try:
        with urllib.request.urlopen(req, timeout=15) as r: raw = json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code in (401, 403): return json.dumps({'badkey': True}).encode()
        raise ValueError('FlightAware answered %s' % e.code)
    out = []
    for f in raw.get('flights') or []:
        if not isinstance(f, dict) or f.get('cancelled'): continue
        if not (f.get('actual_off') or f.get('actual_out')): continue  # only flights that really left
        o, oc = _code(f.get('origin')); d, dc = _code(f.get('destination'))
        out.append({'cs': f.get('ident_iata') or f.get('ident') or '', 'from': o, 'fromCity': oc, 'to': d, 'toCity': dc,
                    'dep': f.get('actual_off') or f.get('actual_out'), 'arr': f.get('actual_on') or f.get('actual_in'),
                    'status': f.get('status') or '', 'diverted': bool(f.get('diverted'))})
        if len(out) == 5: break
    data = json.dumps({'flights': out, 'used': k['used'], 'limit_at': LOG_MONTH_LIMIT}).encode()
    with LOCK: CACHE[ck] = (time.time(), data, 'application/json')
    return data

ETA_DAY_LIMIT = 10  # real landing times for planes near the house: at most 10 a day (about 300 a month), leaving the rest of the 900 for Follow a flight and the logbook
def fa_eta(cs, near=False):
    """Real landing time for a flight from FlightAware (same key and same monthly limit as the logbook)."""
    cs = ''.join(c for c in (cs or '').upper() if c.isalnum())[:8]
    k = _keys()
    if not cs or not k.get('aeroapi'): return None
    ck = 'eta:' + cs
    with LOCK:
        hit = CACHE.get(ck)
        if hit and time.time() - hit[0] < 1800: return hit[1]
    month, day = time.strftime('%Y-%m'), time.strftime('%Y-%m-%d')
    if k.get('month') != month: k['month'], k['used'] = month, 0
    if k.get('eta_day') != day: k['eta_day'], k['eta_used'] = day, 0
    if k.get('used', 0) >= LOG_MONTH_LIMIT or (near and k.get('eta_used', 0) >= ETA_DAY_LIMIT): return None
    k['used'] = k.get('used', 0) + 1
    if near: k['eta_used'] = k.get('eta_used', 0) + 1
    _save_keys(k)
    req = urllib.request.Request(AEROAPI + 'flights/' + urllib.parse.quote(cs) + '?ident_type=designator',
                                 headers={'x-apikey': k['aeroapi'], 'Accept': 'application/json', 'User-Agent': 'KannerKreationsJumbotron/5'})
    out = None
    try:
        with urllib.request.urlopen(req, timeout=15) as r: raw = json.loads(r.read())
        fl = [f for f in raw.get('flights') or [] if isinstance(f, dict) and not f.get('cancelled')]
        live = [f for f in fl if (f.get('actual_off') or f.get('actual_out')) and not (f.get('actual_on') or f.get('actual_in'))]
        f = live[0] if live else None
        if f:
            o, oc = _code(f.get('origin')); d, dc = _code(f.get('destination'))
            out = {'on': f.get('estimated_on') or f.get('scheduled_on'), 'in': f.get('estimated_in') or f.get('scheduled_in'),
                   'sched_in': f.get('scheduled_in'), 'from': o, 'to': d, 'src': 'FlightAware'}
    except Exception:
        out = None
    with LOCK: CACHE[ck] = (time.time(), out)
    return out
def _iso(t):
    try:
        import datetime
        return datetime.datetime.fromisoformat(str(t).replace('Z', '+00:00')).timestamp()
    except Exception: return None

# Sharper map everywhere, ocean included: Esri World Imagery with the owner's own free key (kept outside the program folder)
ESRI = os.environ.get('JUMBO_ESRI', 'https://ibasemaps-api.arcgis.com/arcgis/rest/services/World_Imagery/MapServer/tile/')
ESRI_LABELS = os.environ.get('JUMBO_ESRI_LABELS', 'https://static-map-tiles-api.arcgis.com/arcgis/rest/services/static-basemap-tiles-service/v1/arcgis/imagery/labels/static/tile/')
def air_esri(q):
    k = _keys().get('esri')
    if not k: raise FileNotFoundError
    z, x, y = (int(q.get(n, ['0'])[0]) for n in ('z', 'x', 'y'))
    if not (0 <= z <= 19 and 0 <= x < 2 ** z and 0 <= y < 2 ** z): raise ValueError('bad tile')
    base = ESRI_LABELS if q.get('k', [''])[0] == 'labels' else ESRI
    req = urllib.request.Request(base + '%d/%d/%d?token=%s' % (z, y, x, urllib.parse.quote(k)), headers={'User-Agent': 'KannerKreationsJumbotron/5'})
    with urllib.request.urlopen(req, timeout=15) as r: body = r.read(); ct = r.headers.get('Content-Type', 'image/jpeg')
    if not ct.startswith('image/'): raise ValueError('no picture')
    return body, ct

PRIVATE_DIR = os.path.join(os.path.expanduser('~'), 'jumbotron-private')  # the owner's own photos: never in the program folder, GitHub or updates

def air_mine(q):
    """A photo the owner put on the Pi himself, named after the tail number, like ~/jumbotron-private/N12345.jpg"""
    reg = ''.join(c for c in q.get('reg', [''])[0].upper() if c.isalnum() or c == '-')[:10]
    if not reg or not os.path.isdir(PRIVATE_DIR): raise FileNotFoundError
    for name in os.listdir(PRIVATE_DIR):
        base, ext = os.path.splitext(name)
        if base.upper() == reg and ext.lower() in ('.jpg', '.jpeg', '.png', '.webp'):
            with open(os.path.join(PRIVATE_DIR, name), 'rb') as f:
                return f.read(), {'.png': 'image/png', '.webp': 'image/webp'}.get(ext.lower(), 'image/jpeg')
    raise FileNotFoundError

def air_key_status():
    k = _keys(); month = time.strftime('%Y-%m')
    return json.dumps({'set': bool(k.get('aeroapi')), 'used': k.get('used', 0) if k.get('month') == month else 0, 'limit_at': LOG_MONTH_LIMIT, 'esri': bool(k.get('esri'))}).encode()

try:
    sys.path.insert(0, HERE); import leds as LEDS
except Exception:
    LEDS = None
try:
    import power_watch as POWER   # AK's power check (Dec 21): reads the Pi's own low-voltage flag every 2 s and logs changes to power.log
except Exception:
    POWER = None
def power_text():
    v = POWER.latest() if POWER else None
    if v is None: return 'Power: not measured'
    n = int(v, 16)
    if n & 0x1: return 'Power: LOW VOLTAGE right now (' + v + ')'
    if n & 0x10000: return 'Power: OK now, but the voltage dipped since the Pi started (' + v + ')'
    return 'Power: OK (' + v + ')'

def my_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(('10.255.255.255', 1)); ip = s.getsockname()[0]; s.close(); return ip
    except Exception: return '127.0.0.1'

BOOT = '%d-%d' % (time.time() * 1000, os.getpid())   # changes every time the helper starts
def version():
    try: return open(os.path.join(HERE, 'VERSION.txt')).read().strip()
    except Exception: return '?'

UPDATE_PAGE = '''<!DOCTYPE html><html><head><meta charset="utf-8"><title>Update the Jumbotron</title>
<style>body{font-family:Arial,sans-serif;background:#021d47;color:#fff;max-width:640px;margin:40px auto;padding:0 20px}
h1{font-size:30px}.box{background:#0a2f66;padding:24px;border-radius:12px;border-left:8px solid #F86521}
input[type=file]{font-size:18px;margin:16px 0}button{font-size:22px;padding:12px 28px;background:#F86521;color:#fff;border:0;border-radius:8px;cursor:pointer}
.v{opacity:.7}</style></head><body><h1>Kanner Kreations Jumbotron</h1><p class="v">Installed now: version __V__</p>
<div class="box"><b>1.</b> Click <b>Choose File</b> and pick the <b>jumbotron.zip</b> file you downloaded.<br><b>2.</b> Click <b>Update</b>.<br>
<form method="POST" action="/update" enctype="multipart/form-data"><input type="file" name="zip" accept=".zip"><br><button type="submit">Update</button></form></div></body></html>'''

# ---------- the Kosel from EarthCam: shown only after YouTube itself says it is EarthCam's, it is the Western Wall, and it is live right now ----------
EC_ID = '77akujLn4k8'                          # EarthCam's "Jerusalem Western Wall" stream (running since Feb 28, 2026)
EC_STREAMS = 'https://www.youtube.com/@earthcam/streams'
EC = {'t': 0, 'r': None}
def yt_page(u):
    h = {'User-Agent': 'Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36', 'Accept-Language': 'en-US,en;q=0.9', 'Cookie': 'SOCS=CAI'}
    return _get(u, h, 14)[0].decode('utf-8', 'replace')
def ec_check(vid, page):
    """'' when this video is really EarthCam's live Western Wall camera, otherwise the reason it isn't."""
    m = re.search(r'"videoDetails":\{"videoId":"([\w-]{11})","title":"((?:[^"\\]|\\.)*)"', page)
    if not m or m.group(1) != vid: return 'YouTube did not say what this video is'
    title = json.loads('"' + m.group(2) + '"'); a = re.search(r'"videoDetails":\{.{0,6000}?"author":"((?:[^"\\]|\\.)*)"', page, re.S)
    if not a or a.group(1).strip().lower() != 'earthcam': return 'the video is not from EarthCam'
    if not re.search(r'western wall|kotel', title, re.I): return 'the video is not the Western Wall: ' + title[:60]
    if '"isLiveNow":true' not in page: return "EarthCam's camera is not live right now"
    if '"playableInEmbed":false' in page: return "EarthCam doesn't allow this video on other screens"
    return ''
def earthcam():
    if EC['r'] and time.time() - EC['t'] < 240: return EC['r']
    why = ''; tried = []
    def go(v):
        tried.append(v); return ec_check(v, yt_page('https://www.youtube.com/watch?v=' + v))
    try:
        good = EC['r'] and EC['r'].get('id') or EC_ID; why = go(good)
        if why:                                 # EarthCam restarted it under a new address: look only at their own live list, and check each one the same way
            pg = yt_page(EC_STREAMS); ids = []
            for m in re.finditer(r'"(?:videoId|contentId)":"([\w-]{11})"', pg):
                if re.search(r'western wall|kotel', pg[max(0, m.start() - 3000):m.end() + 3000], re.I) and m.group(1) not in ids + tried: ids.append(m.group(1))
            for v in ids[:5]:
                if not go(v): good, why = v, ''; break
        r = {'id': '' if why else good, 'why': why}
    except Exception as e: r = {'id': '', 'why': 'YouTube could not be reached: ' + net_reason(e)}
    if r['why']: problem('EarthCam Kosel: ' + r['why'])
    EC.update(t=time.time() if r['id'] else time.time() - 180, r=r); return r

# ---------- AK's own sounds: a second copy outside the program folder, put back if one ever goes missing ----------
SOUND_SLOTS = ('hype', 'period_end', 'penalty', 'penalty_opp', 'fight')
# ---- when Shabbos starts and ends in Far Rockaway (11691). Worked out here from the sun, so it needs no internet. Checked against MyZmanim's page for 11691:
# their sunset is the sun 0.833 degrees down, their '3 stars' is 8.5 degrees down, and candle lighting is 18 minutes before sunset
SHABBOS_FILE = os.path.join(os.path.expanduser('~'), '.jumbotron-shabbos.json')
def shabbos_set(**k):
    try: c = json.load(open(SHABBOS_FILE))
    except Exception: c = {}
    c = {'on': c.get('on', True) is not False, 'end': c.get('end') if c.get('end') in ('72', 'stars') else '72'}
    if k:
        c.update(k); t = SHABBOS_FILE + '.tmp'
        with open(t, 'w') as f: json.dump(c, f)
        os.replace(t, SHABBOS_FILE)
    return c
# ---- the weather: Open-Meteo for the numbers (free, no key), the National Weather Service for the warnings.
# Every answer is kept on the Pi, so a short internet problem doesn't empty the screen; the screen says how old it is
OPENMETEO = os.environ.get('JUMBO_METEO', 'https://api.open-meteo.com/v1/forecast'); GEOMETEO = os.environ.get('JUMBO_METEOGEO', 'https://geocoding-api.open-meteo.com/v1/search'); NWS = os.environ.get('JUMBO_NWS', 'https://api.weather.gov/alerts/active')
WX_KEEP = os.path.join(os.path.expanduser('~'), '.jumbotron-weather-last.json'); WXSET_FILE = os.path.join(os.path.expanduser('~'), '.jumbotron-weather-set.json'); WX_MEM = {'d': None}; WX_LOCK = threading.Lock()
WX_SHOWS = ('now', 'wear', 'hours', 'week', 'more', 'air', 'snow', 'tmap', 'radar'); WXSET_FIRST = {'places': [], 'idle': ['planes'], 'shows': list(WX_SHOWS)}
def wx_idle(v):
    if isinstance(v, str): v = ['planes', 'weather'] if v == 'both' else [v]
    return [k for k in ('planes', 'weather', 'kosel') if k in (v or [])] or ['planes']
SETN = {'n': time.time()}      # changes when anything is saved on the control page, so the screen looks right away
def wxset_clean(j):
    P = []
    for p in (j.get('places') or [])[:12]:
        la, lo = float(p['lat']), float(p['lon']); n = ' '.join(str(p.get('name') or '').split())[:30]
        if not (n and -90 <= la <= 90 and -180 <= lo <= 180): raise ValueError('that place is not complete')
        P.append({'name': n, 'lat': round(la, 3), 'lon': round(lo, 3)})
    return {'v': 3, 'places': P, 'idle': wx_idle(j.get('idle')), 'shows': [s for s in WX_SHOWS if s in (j.get('shows') or [])] or list(WX_SHOWS)}
def wxset_get():
    try:
        j = json.load(open(WXSET_FILE))
        if j.get('v') not in (2, 3): j['shows'] = list(j.get('shows') or []) + ['air', 'snow']     # new screens start switched on
        if j.get('v') != 3: j['shows'] = list(j.get('shows') or []) + ['tmap', 'radar']
        return wxset_clean(j)
    except Exception: return dict(WXSET_FIRST)
def wxset_save(d):
    t = WXSET_FILE + '.tmp'
    with open(t, 'w') as f: json.dump(d, f)
    os.replace(t, WXSET_FILE)
def wx_find(q):
    j = json.loads(fetch(GEOMETEO + '?' + urllib.parse.urlencode({'name': ' '.join(q.split())[:60], 'count': 6, 'language': 'en', 'format': 'json'}), 3600)[0])
    return [{'name': r['name'], 'where': ', '.join(x for x in (r.get('admin1'), r.get('country')) if x and x != r['name']), 'lat': r['latitude'], 'lon': r['longitude']} for r in j.get('results') or []]
def wx_alerts(la, lo):
    if not (17 < la < 72 and -180 <= lo < -64): return []
    j = json.loads(_get(NWS + '?point=%.3f,%.3f' % (la, lo), {'User-Agent': '(KannerKreationsJumbotron, github.com/aykay20/nyi-jumbotron)', 'Accept': 'application/geo+json'}, 12)[0]); out = []; now = time.time()
    def ts(s):
        try: return datetime.datetime.fromisoformat(s).timestamp()
        except Exception: return None
    for f in j.get('features') or []:
        a = f.get('properties') or {}
        if a.get('status') != 'Actual' or a.get('messageType') == 'Cancel' or not a.get('event'): continue
        end = ts(a.get('ends')) or ts(a.get('expires'))
        if end and end < now: continue
        d = re.sub(r'\s+', ' ', a.get('description') or ''); m = re.search(r'\* WHAT\.*\s*(.+?)(?= \* [A-Z]|$)', d); big = a.get('severity') in ('Extreme', 'Severe')
        if any(o['event'] == a['event'] for o in out): continue
        out.append({'event': a['event'], 'ends': end, 'big': big, 'text': (m.group(1) if m else a.get('headline') or d)[:420]})
    out.sort(key=lambda o: (not o['big'], o['ends'] or 0)); return out[:6]
def wx_now(la, lo):
    key = '%.3f,%.3f' % (la, lo); now = time.time()
    with WX_LOCK:
        if WX_MEM['d'] is None:
            try: WX_MEM['d'] = json.load(open(WX_KEEP))
            except Exception: WX_MEM['d'] = {}
        D = WX_MEM['d']; h = D.get(key) or {}
        if now - h.get('at', 0) > 600 and now - h.get('try', 0) > 45:
            h['try'] = now
            try:
                j = json.loads(_get(OPENMETEO + '?' + urllib.parse.urlencode({'latitude': '%.3f' % la, 'longitude': '%.3f' % lo,
                    'current': 'temperature_2m,relative_humidity_2m,apparent_temperature,is_day,weather_code,pressure_msl,wind_speed_10m,wind_direction_10m,wind_gusts_10m',
                    'hourly': 'temperature_2m,apparent_temperature,precipitation_probability,precipitation,snowfall,snow_depth,weather_code,is_day,wind_gusts_10m,uv_index,visibility',
                    'daily': 'weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset,precipitation_probability_max,snowfall_sum,uv_index_max',
                    'temperature_unit': 'fahrenheit', 'wind_speed_unit': 'mph', 'precipitation_unit': 'inch', 'timeformat': 'unixtime', 'timezone': 'auto', 'forecast_days': 8, 'past_days': 1}, safe=','), {'User-Agent': 'KannerKreationsJumbotron/9'}, 15)[0])
                if not isinstance((j.get('current') or {}).get('temperature_2m'), (int, float)) or not (j.get('hourly') or {}).get('time') or not (j.get('daily') or {}).get('time'): raise ValueError('the answer had no numbers')
                h.update(data=j, at=now)
            except Exception as e: h['why'] = str(e)[:160]; problem('weather: %s' % h['why'])
            try: h['alerts'] = wx_alerts(la, lo)
            except Exception as e: problem('weather warnings: %s' % str(e)[:160])   # keep the last ones; the screen drops them when they run out
            if now - h.get('airAt', 0) > 3600:
                try:
                    a = json.loads(_get(AIRMETEO + '?' + urllib.parse.urlencode({'latitude': '%.3f' % la, 'longitude': '%.3f' % lo, 'current': 'us_aqi,us_aqi_pm2_5,us_aqi_pm10,us_aqi_ozone,us_aqi_nitrogen_dioxide,us_aqi_sulphur_dioxide,us_aqi_carbon_monoxide', 'timeformat': 'unixtime', 'timezone': 'auto', 'forecast_days': 1}, safe=','), {'User-Agent': 'KannerKreationsJumbotron/10'}, 12)[0])
                    if isinstance((a.get('current') or {}).get('us_aqi'), (int, float)): h['air'] = {'current': a['current']}; h['airAt'] = now
                except Exception as e: problem('air quality: %s' % str(e)[:160])
            D[key] = h
            for k in sorted(D, key=lambda k: D[k].get('at', 0))[:-14]: D.pop(k, None)
            try:
                with open(WX_KEEP + '.tmp', 'w') as f: json.dump(D, f)
                os.replace(WX_KEEP + '.tmp', WX_KEEP)
            except OSError: pass
    if not h.get('data') or now - h.get('at', 0) > 18 * 3600: return {'why': h.get('why') or 'no answer yet', 'at': 0}
    return {'data': h['data'], 'at': h['at'], 'alerts': h.get('alerts') or [], 'air': h.get('air'), 'airAt': h.get('airAt', 0)}
# the first snow of the winter. A real weather station has to report it (in the U.S.); if the station can't be reached, the weather model has to say so twice, 10 minutes apart
try:
    import geek as GEEK; GEEK.setup(_get, lambda t: problem(t))
except Exception as _e: GEEK = None; print('weather maps are off:', _e)
def maps_check():
    if not GEEK: return 'The map program did not start. Restart the Pi, then try again.'
    import concurrent.futures as F
    la, lo = 40.601, -73.753; T = lambda v: GEEK.radar_times(v)[-1]; big = lambda b: len(b) > 60 or 1 / 0
    J = [('Temperature, wind and storm fuel map', GEEK.grid), ('Radar, whole country', lambda: big(GEEK.radar_img('us', la, lo, T('us')))), ('Radar near you', lambda: big(GEEK.radar_img('near', la, lo, T('near')))), ('Backup radar', lambda: big(GEEK.radar_img('us', la, lo, 0, 'noaa'))), ('Hurricanes', GEEK.storms), ('Hottest and coldest', GEEK.spots), ('Forecast battle', lambda: GEEK.battle(la, lo)), ('Report card', lambda: GEEK.report(la, lo)), ('Air pressure', lambda: GEEK.press(la, lo)), ('Air above the house', lambda: GEEK.aloft(la, lo)), ('This day in history', lambda: GEEK.history(la, lo))]
    def one(f):
        t = time.time()
        try: q = f()
        except Exception as e: return '\u274c', net_reason(e) if isinstance(e, OSError) else str(e)[:140]
        if isinstance(q, dict) and 'd' not in q: return ('\u23f3', 'collecting 86 years, about 15 minutes the first time') if q.get('why') == 'collecting' else ('\u274c', q.get('why'))
        return '\u2705', '%.1f seconds' % (time.time() - t)
    with F.ThreadPoolExecutor(4) as X: R = list(X.map(lambda j: one(j[1]), J))
    return '\n'.join('%s %s: %s' % (a, n, w) for (n, _), (a, w) in zip(J, R))
AIRMETEO = os.environ.get('JUMBO_AIR', 'https://air-quality-api.open-meteo.com/v1/air-quality'); NWSAPI = os.environ.get('JUMBO_NWSAPI', 'https://api.weather.gov')
SNOW_FILE = os.path.join(os.path.expanduser('~'), '.jumbotron-first-snow.json'); SNOW = {'st': None, 'obs': None, 'obsAt': 0, 'model': 0}; SNOW_LOCK = threading.Lock()
NWSH = {'User-Agent': '(KannerKreationsJumbotron, github.com/aykay20/nyi-jumbotron)', 'Accept': 'application/geo+json'}
def winter(): t = time.localtime(); return str(t.tm_year if t.tm_mon >= 7 else t.tm_year - 1)
def snow_mark():
    with open(SNOW_FILE + '.tmp', 'w') as f: json.dump({'winter': winter(), 'at': time.time()}, f)
    os.replace(SNOW_FILE + '.tmp', SNOW_FILE)
def snow_station(la, lo):
    """(is it snowing, when it was reported, the station's name), or None if there is no fresh report"""
    if SNOW['st'] is None or SNOW['st'][0] != (la, lo):
        j = json.loads(_get(NWSAPI + '/points/%.3f,%.3f/stations' % (la, lo), NWSH, 12)[0]); p = [f['properties'] for f in j['features']][:4]
        SNOW['st'] = ((la, lo), [(q['stationIdentifier'], q.get('name') or '') for q in p])
    for sid, name in SNOW['st'][1]:
        q = json.loads(_get(NWSAPI + '/stations/%s/observations/latest' % urllib.parse.quote(sid), NWSH, 12)[0])['properties']
        at = datetime.datetime.fromisoformat(q['timestamp'].replace('Z', '+00:00')).timestamp(); s = str(q.get('textDescription') or '')
        if time.time() - at > 5400 or not (s or q.get('presentWeather')): continue
        falling = [w for w in q.get('presentWeather') or [] if w.get('weather') in ('snow', 'snow_showers') and w.get('modifier') not in ('blowing', 'drifting', 'low_drifting') and not w.get('inVicinity')]
        return bool(falling) or bool(re.search(r'\bsnow\b', s, re.I) and not re.search(r'blowing|drifting|vicinity', s, re.I)), at, name
    return None
def snow_before(la, lo):
    """the last day with real snow before this storm, from the last 3 months: a date, '' for none, None if unknown"""
    try:
        j = json.loads(_get(OPENMETEO + '?' + urllib.parse.urlencode({'latitude': '%.3f' % la, 'longitude': '%.3f' % lo, 'daily': 'snowfall_sum', 'precipitation_unit': 'inch', 'timezone': 'auto', 'past_days': 92, 'forecast_days': 1}), {'User-Agent': 'KannerKreationsJumbotron/10'}, 15)[0])['daily']
        d = [t for t, v in list(zip(j['time'], j['snowfall_sum']))[:-1] if v and v >= .2 and t[5:7] not in ('07', '08', '09')]
        return datetime.date.fromisoformat(d[-1]) if d else ''
    except Exception: return None
def wx_first(la, lo):
    with SNOW_LOCK:
        try: done = json.load(open(SNOW_FILE)).get('winter') == winter()
        except Exception: done = False
        if done: return {'go': False, 'why': 'already shown this winter'}
        d = wx_now(la, lo); c = (d.get('data') or {}).get('current') or {}
        if not c or (c.get('temperature_2m') or 99) > 42: return {'go': False, 'why': 'too warm'}
        at = None; name = ''
        try: r = snow_station(la, lo) if 17 < la < 72 and -180 <= lo < -64 else None
        except Exception as e: r = None; problem('snow station: %s' % str(e)[:160])
        if r:
            SNOW['model'] = 0
            if not r[0]: return {'go': False, 'why': 'not snowing'}
            at, name = r[1], r[2]
        else:
            if c.get('weather_code') not in (71, 73, 75, 85, 86) or time.time() - d.get('at', 0) > 1800: SNOW['model'] = 0; return {'go': False, 'why': 'not snowing'}
            if not SNOW['model']: SNOW['model'] = time.time()
            if time.time() - SNOW['model'] < 600: return {'go': False, 'why': 'checking again'}
        b = snow_before(la, lo); line = '' if b is None else 'First snow of the winter' if b == '' else 'First snow since %s %d' % (b.strftime('%B'), b.day)
        airport = 'JFK Airport' if 'Kennedy' in name else name.split(',')[-1].strip()
        return {'go': True, 'line': line, 'at': ('Reported by %s at %s' % (airport, time.strftime('%I:%M %p', time.localtime(at)).lstrip('0'))) if at and airport else ''}
# his own weekly schedule: what the screen shows by itself, and when. Days: 0 is Sunday, 6 is Shabbos, 7 is Yom Tov
SCHED_FILE = os.path.join(os.path.expanduser('~'), '.jumbotron-schedule.json')
SCHED_SHOW = ('friday', 'weather', 'wear', 'scores', 'next', 'standings', 'planes', 'kosel')
SCHED_FRI = {'id': 'friday', 'on': True, 'days': [5], 'from': '12:00', 'to': '20:30', 'show': ['friday']}
SCHED_FIRST = {'v': 2, 'slots': [SCHED_FRI, {'id': 'shabbos', 'on': True, 'days': [6, 7], 'from': '08:15', 'to': '09:15', 'show': ['weather', 'wear', 'scores']}]}
def sched_clean(j):
    out = []
    for s in (j.get('slots') or [])[:30]:
        a, b = str(s.get('from')), str(s.get('to')); ok = lambda t: re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', t)
        days = sorted({int(d) for d in s.get('days') or [] if int(d) in range(8)}); show = [x for x in SCHED_SHOW if x in (s.get('show') or [])]
        if not (ok(a) and ok(b) and a < b and days and show): raise ValueError('that time is not complete')
        out.append({'id': re.sub(r'\W', '', str(s.get('id')))[:24] or 's', 'on': s.get('on') is not False, 'days': days, 'from': a, 'to': b, 'show': show})
    return {'v': 2, 'slots': out}
def sched_get():
    try:
        j = json.load(open(SCHED_FILE))
        if j.get('v') != 2: j['slots'] = [SCHED_FRI] + list(j.get('slots') or [])
        return sched_clean(j)
    except Exception: return SCHED_FIRST
def sched_save(d):
    t = SCHED_FILE + '.tmp'
    with open(t, 'w') as f: json.dump(d, f)
    os.replace(t, SCHED_FILE)
# countdowns, made on the control page. Saved on the Pi only
COUNT_FILE = os.path.join(os.path.expanduser('~'), '.jumbotron-countdowns.json')
COUNT_UNITS = ('months', 'days', 'hours', 'minutes', 'seconds'); COUNT_COLORS = ('blue', 'navy', 'purple', 'green', 'teal', 'red', 'orange', 'black')
def count_clean(j):
    out = []; seen = set()
    for c in (j.get('list') or [])[:20]:
        name = ' '.join(str(c.get('name') or '').split())[:24]; day = str(c.get('date') or ''); t = str(c.get('time') or '')
        if not name: raise ValueError('Type what it is for.')
        try:
            if not re.fullmatch(r'\d{4}-\d\d-\d\d', day): raise ValueError
            datetime.date.fromisoformat(day)
        except ValueError: raise ValueError('Pick the day.') from None
        if t and not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', t): raise ValueError('That time is not complete.')
        units = [u for u in COUNT_UNITS if u in (c.get('units') or [])]
        if not units: raise ValueError('Pick what to count in.')
        i = re.sub(r'[^a-z0-9]', '', str(c.get('id') or '').lower())[:14]
        if not i or i in seen or i == 'sample': raise ValueError('Something went wrong. Reload this page and try again.')
        seen.add(i)
        out.append({'id': i, 'name': name, 'date': day, 'time': t, 'units': units, 'color': c.get('color') if c.get('color') in COUNT_COLORS else 'blue',
                    'when': c.get('when') if c.get('when') in ('turns', 'all', 'hand') else 'turns', 'lights': c.get('lights') is not False})
    return {'v': 1, 'list': out}
def count_get():
    try: return count_clean(json.load(open(COUNT_FILE)))
    except Exception: return {'v': 1, 'list': []}
def count_save(d):
    t = COUNT_FILE + '.tmp'
    with open(t, 'w') as f: json.dump(d, f)
    os.replace(t, COUNT_FILE)
def sun_down(noon, deg):
    import leds
    a, b = noon, noon + 9 * 3600     # the sun only goes down between midday and 9 hours later
    while b - a > .5:
        m = (a + b) / 2
        if leds.sun_height(m, 40.601, -73.762) > -deg: a = m
        else: b = m
    return a
def shabbos(now=None):
    now = now or time.time(); c = shabbos_set(); day = int(now // 86400) - 8
    while True:
        day += 1
        if time.gmtime(day * 86400).tm_wday != 4: continue
        noon = day * 86400 + 17 * 3600; s = sun_down(noon, .833) - 18 * 60; sat = noon + 86400
        stars = sun_down(sat, 8.5); r72 = sun_down(sat, .833) + 72 * 60
        up = lambda t: math.ceil(t / 60) * 60
        e = up(stars if c['end'] == 'stars' else r72)
        if e + 6 * 3600 > now: return {'s': int(s // 60 * 60), 'e': e, 'stars': up(stars), 'r72': up(r72), 'on': c['on'], 'end': c['end']}

SOUND_COPY = os.path.expanduser('~/.jumbotron-sounds')
def sound_names():
    try: d = json.load(open(os.path.join(HERE, 'sounds', 'names.json'))); return d if isinstance(d, dict) else {}
    except Exception: return {}
def keep_sounds():
    try:
        here = os.path.join(HERE, 'sounds'); os.makedirs(here, exist_ok=True); os.makedirs(SOUND_COPY, exist_ok=True)
        for n in [k + '.mp3' for k in SOUND_SLOTS + ('anthem_us', 'anthem_ca')] + ['names.json']:
            a, b = os.path.join(here, n), os.path.join(SOUND_COPY, n); ha, hb = [os.path.isfile(x) and os.path.getsize(x) > 0 for x in (a, b)]
            if ha and (not hb or os.path.getmtime(a) != os.path.getmtime(b) or os.path.getsize(a) != os.path.getsize(b)): shutil.copy2(a, b + '.new'); os.replace(b + '.new', b)
            elif hb and not ha: shutil.copy2(b, a); problem('put back a missing sound: ' + n)
    except Exception as e: problem('could not copy the sounds: %s' % e)

def install_zip(data):
    zf = zipfile.ZipFile(io.BytesIO(data))
    names = [n for n in zf.namelist() if n.endswith('index.html')]
    if not names: raise ValueError('That zip has no index.html in it. Pick the jumbotron.zip file.')
    root = min(names, key=len)[:-len('index.html')]  # works whether the files sit at the top or inside a folder
    tmp = tempfile.mkdtemp(prefix='jumbo_')
    for n in zf.namelist():
        if not n.startswith(root) or n.endswith('/'): continue
        rel = n[len(root):]
        if '..' in rel.split('/'): continue
        dst = os.path.join(tmp, rel); os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, 'wb') as f: f.write(zf.read(n))
    if not os.path.isfile(os.path.join(tmp, 'index.html')): raise ValueError('Something went wrong unpacking the zip.')
    for name in os.listdir(tmp):
        s, d = os.path.join(tmp, name), os.path.join(HERE, name)
        if os.path.isdir(d): shutil.rmtree(d)
        shutil.move(s, d)
    shutil.rmtree(tmp, ignore_errors=True)
    for f in ('launch.sh', 'jumbotron_server.py'):
        p = os.path.join(HERE, f)
        if os.path.exists(p): os.chmod(p, 0o755)

def read_multipart_file(handler):
    ctype = handler.headers.get('Content-Type', ''); n = int(handler.headers.get('Content-Length', '0'))
    if 'boundary=' not in ctype or n <= 0 or n > 200 * 1024 * 1024: raise ValueError('No file was received.')
    boundary = ('--' + ctype.split('boundary=')[1].strip().strip('"')).encode()
    body = handler.rfile.read(n)
    for part in body.split(boundary):
        if b'filename=' in part and b'\r\n\r\n' in part:
            head, data = part.split(b'\r\n\r\n', 1)
            return data[:-2] if data.endswith(b'\r\n') else data
    raise ValueError('No file was chosen.')


# ---------- follow one flight (typed in on the Pi or on a phone/computer at /track) ----------
TRACK_FILE = os.path.join(HERE, 'track.json')
TRACKS = []   # the flights being followed, and the ones set up for later. Saved on the Pi only
TRACK_LOCK = threading.Lock()
_AIRPORTS = None; _AL_IATA = None
def _airports():
    global _AIRPORTS
    if _AIRPORTS is None:
        try: _AIRPORTS = json.load(open(os.path.join(HERE, 'tracker', 'data', 'airports.json')))
        except Exception: _AIRPORTS = []
    return _AIRPORTS
def _iata_to_icao(code):
    global _AL_IATA
    if _AL_IATA is None:
        _AL_IATA = {}
        try:
            for a in json.load(open(os.path.join(HERE, 'tracker', 'data', 'airlines.json'))):
                if a.get('iata') and a.get('icao'): _AL_IATA.setdefault(a['iata'].upper(), []).append(a['icao'].upper())
        except Exception: pass
    return _AL_IATA.get(code, [])
def _mi(a1, o1, a2, o2):
    import math
    r = math.radians; d1 = r(a2 - a1); d2 = r(o2 - o1)
    x = math.sin(d1 / 2) ** 2 + math.cos(r(a1)) * math.cos(r(a2)) * math.sin(d2 / 2) ** 2
    return 3958.8 * 2 * math.asin(min(1, math.sqrt(x)))
def _dir(a1, o1, a2, o2):
    import math
    r = math.radians
    y = math.sin(r(o2 - o1)) * math.cos(r(a2)); x = math.cos(r(a1)) * math.sin(r(a2)) - math.sin(r(a1)) * math.cos(r(a2)) * math.cos(r(o2 - o1))
    b = (math.degrees(math.atan2(y, x)) + 360) % 360
    return ['north', 'northeast', 'east', 'southeast', 'south', 'southwest', 'west', 'northwest'][int((b + 22.5) // 45) % 8]
def where_words(lat, lon):
    best = None
    for a in _airports():
        try: d = _mi(lat, lon, a[2], a[3])
        except Exception: continue
        if best is None or d < best[0]: best = (d, a[4] or a[0], a)
    if not best: return ''
    d, city, a = best
    if d < 15: return 'Over ' + city
    if d < 40: return 'Near ' + city
    return '%d mi %s of %s' % (round(d / 10) * 10, _dir(a[2], a[3], lat, lon), city)
_TOWNS = None
def town_words(lat, lon):
    """The town under the plane, for the line on the follow screen. A big city counts from farther away than a small town. Far from everything: '' and the airport cities are used."""
    global _TOWNS
    import math
    if _TOWNS is None:
        _TOWNS = {}
        try:
            j = json.load(open(os.path.join(HERE, 'tracker', 'data', 'towns.json'), encoding='utf-8'))
            for n, r, a, o, p in j['towns']: _TOWNS.setdefault((math.floor(a), math.floor(o)), []).append((n, j['regions'][r], a, o, p))
        except Exception: pass
    best = None; span = 1 if abs(lat) < 60 else 2
    for i in (-1, 0, 1):
        for k in range(-span, span + 1):
            for n, r, a, o, p in _TOWNS.get((math.floor(lat) + i, (math.floor(lon) + k + 180) % 360 - 180), ()):
                d = _mi(lat, lon, a, o); rad = min(9, 1.5 + math.sqrt(p * 1000) / 60)
                if best is None or d / rad < best[0]: best = (d / rad, d, n, r, a, o, rad)
    if not best or best[1] > 60: return ''
    q, d, n, r, a, o, rad = best; name = n if r in n else n + ', ' + r
    return 'Over ' + name if d <= max(3, rad) else '%d mi %s of %s' % (round(d), _dir(a, o, lat, lon), name)
# small airlines that fly for the big ones: the ticket says Delta, but in the air the plane uses its own airline's name. Only the high flight numbers are flown by them
PARTNERS = {'DAL': ('RPA', 'EDV', 'SKW'), 'AAL': ('RPA', 'ENY', 'JIA', 'PDT', 'SKW'), 'UAL': ('RPA', 'SKW', 'GJS', 'ASH', 'UCA'), 'ASA': ('QXE', 'SKW'), 'ACA': ('JZA', 'ROU')}
PARTNER_IATA = {'YX': 'RPA', '9E': 'EDV', 'OO': 'SKW', 'MQ': 'ENY', 'OH': 'JIA', 'PT': 'PDT', 'G7': 'GJS', 'YV': 'ASH', 'C5': 'UCA', 'QX': 'QXE'}
def with_partners(big, num):
    n = int(re.match(r'\d+', num).group()); own = [big + num]
    if big not in PARTNERS or n < (1500 if big in ('ASA', 'ACA') else 2900): return own
    return [p + num for p in PARTNERS[big]] + own
def pick_far(hits, waited):
    """Two airlines can use the same number. The one closest to New York is taken; one that is far away only after 3 minutes of looking."""
    hits = sorted(((_mi(40.64, -73.78, a['lat'], a['lon']), code, a) for code, a in hits), key=lambda h: h[0])
    if not hits or (hits[0][0] > 700 and waited < 180): return None, None
    return hits[0][1], hits[0][2]
def flight_codes(q):
    q = ''.join(c for c in q.upper() if c.isalnum())
    import re
    m = re.match(r'^([A-Z]{3})(\d{1,4}[A-Z]?)$', q)
    if m: return with_partners(m.group(1), m.group(2).lstrip('0') or '0') if m.group(1) in PARTNERS else [q]
    m = re.match(r'^([A-Z0-9]{2})(\d{1,4}[A-Z]?)$', q)
    if m:
        num = m.group(2).lstrip('0') or '0'
        if m.group(1) in PARTNER_IATA: return [PARTNER_IATA[m.group(1)] + num]
        big = next((ic for ic in _iata_to_icao(m.group(1)) if ic in PARTNERS), None)
        if big: return with_partners(big, num)
        out = [ic + num for ic in _iata_to_icao(m.group(1))]
        return out[:6]
    return [q] if 3 <= len(q) <= 8 else []
def track_save():
    try:
        with open(TRACK_FILE + '.tmp', 'w') as f: json.dump({'list': TRACKS}, f)
        os.replace(TRACK_FILE + '.tmp', TRACK_FILE)
    except Exception: pass
def _ny_time(day, hm):
    """A day and a time on the clock in New York, as seconds."""
    from zoneinfo import ZoneInfo
    if not re.fullmatch(r'\d{4}-\d\d-\d\d', day or ''): raise ValueError('Pick the day.')
    if not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', hm or ''): raise ValueError('Pick the takeoff time.')
    try: y, m, d = map(int, day.split('-')); return datetime.datetime(y, m, d, int(hm[:2]), int(hm[3:]), tzinfo=ZoneInfo('America/New_York')).timestamp()
    except ValueError: raise ValueError('That day does not exist.') from None
def track_set(q, name='', day='', hm='', change='', hexid=''):
    hexid = hexid.lower() if re.fullmatch('[0-9a-fA-F]{6}', hexid or '') else ''   # tapped on the map: exactly this plane
    codes = flight_codes(q) or ([re.sub('[^A-Z0-9]', '', q.upper())[:8]] if hexid else []); now = time.time()
    if not codes: raise ValueError("That doesn't look like a flight number. Type it like B6 123 or JBU123.")
    name = ' '.join(str(name or '').split())[:20]; when = None
    if day or hm:
        when = _ny_time(day, hm)
        if when < now - 1800: raise ValueError('That time is already over. To follow a flight that left, pick Now.')
        if when > now + 330 * 86400: raise ValueError('That is too far ahead.')
    with TRACK_LOCK:
        old = next((T for T in TRACKS if change and T['id'] == change), None)
        if old and when and old.get('when') == when and old['codes'] == codes: old['name'] = name; track_save(); return old['id']   # only the name changed
        TRACKS[:] = [T for T in TRACKS if T is not old and not (T['codes'] == codes and T.get('when') == when) and not (not when and T['codes'] == codes and (not T.get('when') or T['when'] < now + 7200))]
        if len(TRACKS) >= 8: raise ValueError('That is 8 flights already. Delete one first.')
        T = {'id': os.urandom(4).hex(), 'q': q.strip().upper(), 'name': name, 'codes': codes, 'set': now, 'jump': now, 'state': 'searching', 'events': [], 'cs': None, 'hex': None, 'last': None, 'route': None, 'seen': 0}
        if when: T.update({'when': when, 'jump': 0, 'state': 'sched'})
        elif hexid: T.update({'hex': hexid, 'cs': codes[0]})
        TRACKS.append(T); track_save(); return T['id']
def track_name(i, name):
    with TRACK_LOCK:
        for T in TRACKS:
            if T['id'] == i: T['name'] = ' '.join(str(name or '').split())[:20]
        track_save()
def track_clear(i=''):
    """One flight, or without an id every flight that is being followed now (the ones for later stay)."""
    with TRACK_LOCK: TRACKS[:] = [T for T in TRACKS if (T['id'] != i if i else T.get('when') and not T.get('hex'))]; track_save()
def _event(T, txt):
    ev = T.setdefault('events', [])
    if ev and ev[-1]['txt'] == txt: return
    ev.append({'t': time.time(), 'txt': txt}); del ev[:-8]
def _ac_list(body):
    j = json.loads(body); return j.get('ac') or j.get('aircraft') or []
OPENSKY = os.environ.get('JUMBO_OPENSKY', 'https://opensky-network.org/api/')
def this_trip(P):
    """Only the part since the last takeoff. P = [time, lat, lon, on the ground]."""
    P = sorted(P, key=lambda p: p[0]); k = 0
    for i in range(len(P)):
        if P[i][3] or (i and P[i][0] - P[i - 1][0] > 2400 and _mi(P[i][1], P[i][2], P[i - 1][1], P[i - 1][2]) < 40): k = i
    return P[k:]
def merge_path(own, old):
    """Fills in what the Pi did not see itself. own = [lat, lon, time]."""
    own = [p for p in own if len(p) > 2]; T = [p[2] for p in own]; out = list(own)
    for t, la, lo, g in old:
        if min([abs(t - x) for x in T] or [1e9]) > 45: out.append([round(la, 3), round(lo, 3), round(t)])
    out.sort(key=lambda p: p[2]); r = []
    for p in out:
        if not r or _mi(r[-1][0], r[-1][1], p[0], p[1]) > .5: r.append(p)
    while len(r) > 700: del r[1:-1:2]
    return r
def track_history(T):
    """Where the followed plane was before: from the Pi's own memory, and from OpenSky (free, no account, 100 questions a day)."""
    now = time.time()
    with TRACK_LOCK:
        L = T.get('last')
        if not T.get('q') or not L or L['ground'] or T.get('landed_at') or now < T.get('hist_at', 0): return
        hx, cs, n = T['hex'], T.get('cs'), T.get('hist_n', 0) + 1
        T['hist_n'] = n; T['hist_at'] = now + (90 if n < 4 else 300 if n < 8 else 900)
    with SEEN_LOCK: old = this_trip([list(p) for p in SEEN_AIR.get(hx, [])])
    sky = []
    try:
        c, b = _air_get(OPENSKY + 'tracks/all?icao24=%s&time=0' % hx, 'sky', 2.0)
        if c == 200: sky = this_trip([[p[0], p[1], p[2], 1 if p[5] else 0] for p in (json.loads(b).get('path') or []) if p[1] is not None and p[2] is not None and now - p[0] < 20 * 3600])
    except Exception: pass
    if sky and _mi(sky[-1][1], sky[-1][2], L['lat'], L['lon']) > 60 + 11 * max(0, L['t'] - sky[-1][0]) / 60: sky = []   # an older trip, not this one
    with TRACK_LOCK:
        if T.get('hex') != hx or T.get('cs') != cs or T.get('landed_at'): return
        T['path'] = merge_path(T.get('path', []), sorted(old + sky, key=lambda p: p[0])); r = (T.get('route') or {}).get('from')
        if sky and T['path'] and r and r.get('lat') is not None and _mi(T['path'][0][0], T['path'][0][1], r['lat'], r['lon']) < 12: T['hist_at'] = now + 1800   # complete
        track_save()
# ---- "Cool planes": our own leaderboard. Emergencies, military and rare planes anywhere in the world
COOL = {'U2': (92, 'U-2 spy plane', 'Flies at the edge of space'), 'B2': (93, 'B-2 stealth bomber', 'One of about 20 ever made'), 'B21': (95, 'B-21 stealth bomber', 'The newest bomber there is'), 'B52': (89, 'B-52 bomber', 'Flying since the 1950s'), 'B1': (87, 'B-1 bomber', 'Faster than sound'),
 'WB57': (90, 'NASA WB-57', 'NASA research plane, flies very high'), 'SR71': (99, 'SR-71 Blackbird', 'The fastest jet ever'), 'Q4': (86, 'Global Hawk drone', 'Big spy drone with no pilot'), 'Q9': (74, 'Reaper drone', 'No pilot on board'), 'R135': (78, 'RC-135 spy plane', 'Listens from far away'), 'E6': (82, 'E-6 Mercury', 'Navy flying command post'), 'E3TF': (77, 'E-3 radar plane', 'The big spinning radar dish'), 'E3CF': (77, 'E-3 radar plane', 'The big spinning radar dish'), 'E8': (78, 'E-8 radar plane', 'Watches the ground from above'), 'E737': (74, 'E-7 radar plane', 'Flying radar station'), 'E2': (68, 'E-2 Hawkeye', 'Radar plane from aircraft carriers'),
 'F22': (85, 'F-22 Raptor', 'Stealth fighter'), 'F35': (84, 'F-35 fighter', 'Stealth fighter'), 'VF35': (84, 'F-35 fighter', 'Stealth fighter'), 'F16': (76, 'F-16 fighter', 'Fighter jet'), 'F15': (77, 'F-15 fighter', 'Fighter jet'), 'F18': (76, 'F-18 fighter', 'Fighter jet'), 'F18H': (76, 'F-18 fighter', 'Fighter jet'), 'F18S': (77, 'F-18 Super Hornet', 'Navy fighter jet'), 'A10': (78, 'A-10 Warthog', 'Attack plane'), 'EUFI': (77, 'Eurofighter Typhoon', 'Fighter jet'), 'RFAL': (77, 'Rafale fighter', 'French fighter jet'), 'HAR': (79, 'Harrier jump jet', 'Can land straight down'), 'AV8B': (79, 'Harrier jump jet', 'Can land straight down'), 'T38': (62, 'T-38 Talon', 'Training jet for pilots and astronauts'), 'HAWK': (58, 'Hawk jet', 'Training jet'),
 'V22': (66, 'V-22 Osprey', 'Half helicopter, half plane'), 'P8': (58, 'P-8 Poseidon', 'Hunts submarines'), 'P3': (60, 'P-3 Orion', 'Hunts submarines'), 'C5M': (72, 'C-5 Galaxy', 'The biggest plane the US military has'), 'C5': (72, 'C-5 Galaxy', 'The biggest plane the US military has'), 'KC46': (52, 'KC-46 tanker', 'Fills up other planes in the air'), 'K35R': (54, 'KC-135 tanker', 'Fills up other planes in the air'), 'A400': (55, 'A400M Atlas', 'Military cargo plane'), 'C17': (46, 'C-17 Globemaster', 'Big military cargo plane'), 'IL76': (56, 'Ilyushin Il-76', 'Russian-made cargo plane'), 'H47': (48, 'Chinook helicopter', 'Two big rotors'), 'H64': (60, 'Apache helicopter', 'Attack helicopter'), 'C130': (38, 'C-130 Hercules', 'Military cargo plane'), 'C30J': (38, 'C-130 Hercules', 'Military cargo plane'),
 'A124': (88, 'Antonov An-124', 'One of the biggest planes in the world'), 'AN22': (92, 'Antonov An-22', 'The biggest propeller plane ever'), 'BLCF': (87, '747 Dreamlifter', 'Carries pieces of new 787s'), 'A337': (87, 'Airbus Beluga XL', 'Looks like a whale, carries wings'), 'A3ST': (89, 'Airbus Beluga', 'Looks like a whale'), 'SGUP': (93, 'NASA Super Guppy', 'The nose swings open'), 'B74S': (83, 'Boeing 747SP', 'The short 747. Only a few still fly'), 'L101': (91, 'Lockheed TriStar', 'The last one flying launches rockets'), 'SHIP': (80, 'Blimp', 'An airship'), 'B17': (90, 'B-17 Flying Fortress', 'Bomber from World War 2'), 'B29': (92, 'B-29 Superfortress', 'Bomber from World War 2'), 'LANC': (92, 'Lancaster bomber', 'Bomber from World War 2'), 'DC3': (64, 'Douglas DC-3', 'Airliner from the 1930s'), 'SPIT': (76, 'Spitfire', 'Fighter from World War 2')}
RARE_ASK = ('A124', 'BLCF', 'A337', 'A3ST', 'SGUP', 'B74S', 'L101', 'SHIP', 'B17', 'B29', 'LANC', 'AN22', 'DC3', 'SPIT')
COOLS = {'t': 0, 'busy': False, 'src': {}}; COOL_LOCK = threading.Lock()
def cool_rank(a, why=''):
    t = str(a.get('t') or '').upper(); cs = str(a.get('flight') or '').strip().upper(); mil = int(a.get('dbFlags') or 0) & 1; sq = str(a.get('squawk') or '')
    if a.get('lat') is None or a.get('lon') is None or a.get('alt_baro') == 'ground' or (a.get('seen_pos') or 0) > 90 or not (a.get('gs') or 0) > 20: return None
    name = COOL.get(t, (0, '', ''))[1]
    if sq == '7700': return 100, 'EMERGENCY', name, 'Sending the emergency signal'
    if sq == '7500': return 98, 'HIJACK CODE', name, 'Almost always sent by mistake'
    if sq == '7600' and why: return 81, 'RADIO PROBLEM', name, 'Its radio is not working'
    if mil and t in ('B742', 'E4') and str(a.get('hex') or '').lower().startswith('a'): return 96, '', 'US flying command center', 'Air Force One or the "Doomsday plane"'
    if mil and cs in ('AF1', 'AF2'): return 99, '', 'Air Force One' if cs == 'AF1' else 'Air Force Two', 'The president\'s plane' if cs == 'AF1' else 'The vice president\'s plane'
    if t in COOL: return COOL[t][0], '', name, COOL[t][2]
    return None
def cool_fetch():
    now = time.time(); S = COOLS['src']
    def ask(key, url, kind, gap, every):
        old = S.get(key)
        if old and now - old[0] < every: return
        try:
            c, b = _air_get(url, kind, gap)
            if c == 200: S[key] = (time.time(), _ac_list(b)); return
        except Exception: pass
        S[key] = (now - every + 60, old[1] if old and now - old[0] < 900 else [])   # try again in a minute
    try:
        for q in ('7700', '7500', '7600'): ask(q, ADSBFI + 'v2/sqk/' + q, 'fi', 1.3, 100)
        ask('mil', ADSBFI + 'v2/mil', 'fi', 1.3, 170)
        n = 0
        for t in RARE_ASK:   # adsb.lol allows 500 questions a day: each kind about once in 90 minutes, two at a time
            if n < 2 and now - S.get(t, (0,))[0] > 5400: n += 1; ask(t, ADSBLOL + 'v2/type/' + t, 'lol', 3.0, 5400)
    finally:
        COOLS['t'] = time.time(); COOLS['busy'] = False
def air_cool():
    now = time.time()
    with COOL_LOCK:
        go = not COOLS['busy'] and now - COOLS['t'] > (15 if len(COOLS['src']) < 18 else 60)
        if go: COOLS['busy'] = True
    if go: threading.Thread(target=cool_fetch, daemon=True).start()
    P = {}
    for key, (at, L) in list(COOLS['src'].items()):
        for a in L:
            hx = str(a.get('hex') or '').lower()
            if hx.startswith('~') or len(hx) != 6: continue
            r = cool_rank(a, key)
            if r and key in RARE_ASK and now - at > 600: r = (r[0] - 25,) + r[1:]   # that position is old
            if r and (hx not in P or r[0] > P[hx][0]): P[hx] = (*r, a, at)
    out = []; per = {}
    for hx, (sc, flag, name, why, a, at) in sorted(P.items(), key=lambda x: -x[1][0]):
        k = name or a.get('t') or '?'
        if not flag and per.get(k, 0) >= 2: continue
        per[k] = per.get(k, 0) + 1; b = dict(a); b['seen_pos'] = round((a.get('seen_pos') or 0) + now - at)
        out.append({'hex': hx, 'score': sc, 'flag': flag, 'name': name, 'why': why, 'where': town_words(a['lat'], a['lon']) or 'Over the ocean, or far from any town', 'ac': {k: b[k] for k in ('hex', 'flight', 't', 'r', 'lat', 'lon', 'alt_baro', 'alt_geom', 'gs', 'track', 'baro_rate', 'squawk', 'dbFlags', 'category', 'emergency', 'seen_pos', 'desc') if k in b}})
        if len(out) >= 24: break
    return json.dumps({'list': out, 'loading': not COOLS['t']})
PATHS = {}; SKY_LOG = []
def air_path(q):
    """The whole trip of the plane that was tapped: where it really flew, and its route checked against where it is."""
    hx = re.sub('[^0-9a-f]', '', q.get('hex', [''])[0].lower())[:6]; cs = re.sub('[^A-Z0-9]', '', q.get('cs', [''])[0].upper())[:8]; now = time.time()
    lat, lon = float(q['lat'][0]), float(q['lon'][0]); L = {'lat': lat, 'lon': lon, 'ground': q.get('g', ['0'])[0] == '1'}
    if len(hx) != 6: raise ValueError('hex')
    c = PATHS.get((hx, cs))
    if not c or now - c['t'] > 300:
        for k in [k for k, v in PATHS.items() if now - v['t'] > 3600]: del PATHS[k]
        sky = []; SKY_LOG[:] = [t for t in SKY_LOG if now - t < 86400]
        if not L['ground'] and len(SKY_LOG) < 65:   # OpenSky allows about 100 questions a day; the rest is for the flights he follows
            SKY_LOG.append(now)
            try:
                code, b = _air_get(OPENSKY + 'tracks/all?icao24=%s&time=0' % hx, 'sky', 2.0)
                if code == 200: sky = this_trip([[p[0], p[1], p[2], 1 if p[5] else 0] for p in (json.loads(b).get('path') or []) if p[1] is not None and p[2] is not None and now - p[0] < 20 * 3600])
            except Exception: pass
            if sky and _mi(sky[-1][1], sky[-1][2], lat, lon) > 60 + 11 * max(0, now - sky[-1][0]) / 60: sky = []
        r = pick_route(hx, cs, L) if re.fullmatch(r'[A-Z]{3}\d{1,4}[A-Z]{0,2}', cs) else None
        c = PATHS[(hx, cs)] = {'t': now, 'sky': sky, 'route': r}
    with SEEN_LOCK: old = this_trip([list(p) for p in SEEN_AIR.get(hx, [])])
    path = merge_path([], sorted(old + c['sky'], key=lambda p: p[0])); r = c['route'] or {}; f, d = r.get('from'), r.get('to')
    if path and f and d and None not in (f.get('lat'), d.get('lat')):   # the list may know only the way back
        a = lambda x: _mi(path[0][0], path[0][1], x['lat'], x['lon'])
        if a(d) < 15 < a(f): f, d = d, f
        elif a(f) > 15 and _mi(lat, lon, d['lat'], d['lon']) - a(d) > 40 and a(f) - _mi(lat, lon, f['lat'], f['lon']) > 40: f, d = d, f   # it is flying away from that city
    return json.dumps({'path': path, 'from': f, 'to': d, 'checked': bool(c['route'])})
def _off(last, c):
    """How many degrees the plane's nose points away from a city."""
    r = math.radians; a1, o1, a2, o2 = last['lat'], last['lon'], c['lat'], c['lon']
    b = math.degrees(math.atan2(math.sin(r(o2 - o1)) * math.cos(r(a2)), math.cos(r(a1)) * math.sin(r(a2)) - math.sin(r(a1)) * math.cos(r(a2)) * math.cos(r(o2 - o1))))
    return abs((b - (last.get('trk') or 0) + 540) % 360 - 180)
def _turn_round(T):
    """The route list only knows one direction for a flight number. When the plane leaves from the city it was supposed to land in, turn the route around."""
    r = T.get('route') or {}
    if not (r.get('from') and r.get('to')): return
    r['from'], r['to'] = r['to'], r['from']; T['turned'] = True
    for k in ('landed_at', 'ground_ok', 'gnd', 'land_on', 'sure', 'p0', 'back', 'lastcity', 'hist_at', 'hist_n'): T.pop(k, None)
    f = r['from']; pts = T.get('path', []); near = max([i for i, p in enumerate(pts) if _mi(p[0], p[1], f['lat'], f['lon']) < 12] or [-1])
    T['path'] = pts[near:] if near >= 0 else pts     # the line starts over at the city it left from
def _leg_check(T, last, prev, now):
    """Is the plane really flying toward the city in the route? Returns True when it has landed there.
    Once it is clear where the plane is going, the direction is locked ('sure') until it has really landed: planes circle, climb a little and fly the wrong way for a while before a landing."""
    r = T.get('route') or {}; f, d = r.get('from'), r.get('to')
    if not (f and d and f.get('lat') is not None and d.get('lat') is not None): return False
    g = last['ground']; D = _mi(f['lat'], f['lon'], d['lat'], d['lon'])
    def to(p, c): return _mi(p[0], p[1], c['lat'], c['lon'])
    me = (last['lat'], last['lon']); dto, dfr = to(me, d), to(me, f)
    if not g and last['alt'] > 3000: T['flew'] = True
    if T.get('landed_at'):
        if g: T['ground_ok'] = True
        elif (last['alt'] > 1800 and last['vr'] > 300) or last['alt'] > 6000:
            if not T.get('ground_ok') and now - T['landed_at'] < 900 and dto < 30:   # it did not touch down: it goes around and tries again
                T.pop('landed_at'); T['state'] = 'air'; _event(T, 'Going around for another try'); return False
            if now - T['landed_at'] > 120: _turn_round(T); T['flew'] = True; T['sure'] = True; _event(T, 'Took off again'); return False   # the next trip of the same plane
        return True
    down = g and dto < 12
    if D <= 40: return bool(T.get('flew')) and down
    # not heard for a long time, close to the airport: it can have landed and left again in between
    if prev and last['t'] - prev.get('t', last['t']) > 1200 and to((prev['lat'], prev['lon']), d) < 60:
        for k in ('sure', 'p0', 'back', 'flew'): T.pop(k, None)
        T['path'] = []; T['flew'] = not g and last['alt'] > 3000
    if g and T.get('flew') and dfr < 12: _turn_round(T); return True   # it landed in the other city
    if not T.get('sure'):
        if g:
            if dto < 12 and not T.get('flew'): _turn_round(T)   # standing at the city it was supposed to land in
            elif dfr < 12: T['p0'] = [last['lat'], last['lon']]
            return bool(T.get('flew')) and down
        # 1. where this trip started  2. which city it got closer to  3. only then: where it points right now
        p0 = T.setdefault('p0', [last['lat'], last['lon']]); st = (T.get('path') or [p0])[0]; need = max(8, min(25, .2 * D)); turn = None
        for q in (st, p0):
            if to(q, f) < 12 and to(q, d) > 25 and to(me, f) > 5 and last['alt'] > 1000 and (dfr > 25 or last['vr'] > 500): turn = False; break
            if to(q, d) < 12 and to(q, f) > 25 and to(me, d) > 5 and last['alt'] > 1000 and (dto > 25 or last['vr'] > 500): turn = True; break
            if to(q, d) - dto > need and dfr - to(q, f) > need / 2: turn = False; break
            if to(q, f) - dfr > need and dto - to(q, d) > need / 2: turn = True; break
        if turn is not None:
            if turn: _turn_round(T)
            T['sure'] = True; return False
        up = last['vr'] > 500 and last['alt'] < 12000 and dto < 25 and dfr > dto + 15                      # climbing out of the city it was supposed to land in
        dn = last['vr'] < -300 and last['alt'] < 6000 and dfr < 25 and dto > dfr + 15                      # coming down at the city it was supposed to come from
        bk = dfr > 15 and dto > 10 and last['alt'] > 8000 and _off(last, f) < 40 and _off(last, d) > 130   # flying straight at that city
        w = 'up' if up else 'dn' if dn else 'bk' if bk else ''; o = T.get('back') if isinstance(T.get('back'), list) else ['', 0]
        T['back'] = [w, now] if w != o[0] else o
        if w and now - T['back'][1] >= (25 if w == 'up' else 40): _turn_round(T); return False
    return bool(T.get('flew')) and down
VRS = 'https://vrs-standing-data.adsb.lol/routes/'   # a second free list of routes (Virtual Radar Server standing data, public domain)
def route_fit(f, t, L, gnd=None):
    """How many miles out of the way the plane is for this route. Under 0 = it stands at one of its two airports, None = this route cannot be right."""
    a, b, D = _mi(L['lat'], L['lon'], f['lat'], f['lon']), _mi(L['lat'], L['lon'], t['lat'], t['lon']), _mi(f['lat'], f['lon'], t['lat'], t['lon'])
    if gnd and min(_mi(gnd[0], gnd[1], f['lat'], f['lon']), _mi(gnd[0], gnd[1], t['lat'], t['lon'])) > 12: return None   # it took off somewhere else
    if L['ground']: return -2 if a < 12 else -1 if b < 12 else None
    x = a + b - D
    return x if x < max(50, .15 * D) else None
def pick_route(hx, cs, L, gnd=None):
    """Both free lists can be out of date, so the answer has to fit where the plane really is."""
    legs = []; air = num = None; ok = False
    try:
        c, b = _air_get(VRS + cs[:2] + '/' + cs + '.json', 'vrs', 1.0)
        if c == 200:
            A = [{'code': a.get('iata') or a.get('icao'), 'city': a.get('location') or a.get('name'), 'lat': a.get('lat'), 'lon': a.get('lon'), 'elev': a.get('alt_feet')} for a in json.loads(b).get('_airports') or []]
            legs += list(zip(A, A[1:]))
        ok = c in (200, 404)
    except Exception: pass
    try:
        fr = json.loads(air_info({'hex': [hx], 'cs': [cs]})).get('flightroute') or {}; ok = True
        def ap(a): return a and {'code': a.get('iata_code') or a.get('icao_code'), 'city': a.get('municipality') or a.get('name'), 'lat': a.get('latitude'), 'lon': a.get('longitude'), 'elev': a.get('elevation')}
        air = (fr.get('airline') or {}).get('name'); num = fr.get('callsign_iata'); o, d = ap(fr.get('origin')), ap(fr.get('destination'))
        if o and d: legs.append((o, d))
    except Exception: pass
    if not ok: return None   # no answer from either list: ask again later
    legs = [(o, d) for o, d in legs if None not in (o['lat'], o['lon'], d['lat'], d['lon'])]; best = None
    for o, d in legs:
        x = route_fit(o, d, L, gnd)
        if x is not None and (best is None or min(x, 0) < min(best[0], 0)): best = (x, o, d)   # the first one that fits, but one that starts here is better
    out = {'from': None, 'to': None, 'airline': air, 'num': num or ''}
    if best: out['from'], out['to'] = dict(best[1]), dict(best[2])
    elif gnd:   # not on any list: at least the airport where it stood
        a = min(_airports(), key=lambda a: abs(a[2] - gnd[0]) + abs(a[3] - gnd[1]), default=None)
        if a and _mi(a[2], a[3], gnd[0], gnd[1]) < 8: out['from'] = {'code': a[0] or a[1], 'city': a[4], 'lat': a[2], 'lon': a[3]}
    return out
def one_plane(hexid):
    """The newest position of one plane. When adsb.fi is busy, or has only an old position, a second free source is asked."""
    ac = None; err = None
    try:
        c, b = _air_get(ADSBFI + 'v2/hex/' + hexid, 'fi', 1.3)
        if c == 200: ac = next((a for a in _ac_list(b) if a.get('lat') is not None), None)
        else: err = ValueError('adsb.fi answered %s' % c)
    except Exception as e: err = e
    if err or (ac and (ac.get('seen_pos') or 0) > 15):
        try:
            c, b = _air_get(ADSBLOL + 'v2/hex/' + hexid, 'lol', 3.0)
            a2 = next((a for a in _ac_list(b) if a.get('lat') is not None), None) if c == 200 else None
            if a2 and (not ac or (a2.get('seen_pos') or 0) < (ac.get('seen_pos') or 0)): ac = a2
        except Exception: pass
    if err and not ac: raise err
    return ac
def _landed(T, now):
    if T.get('state') != 'landed':
        d = (T.get('route') or {}).get('to') or {}; _event(T, 'Landed in ' + (d.get('city') or d.get('code') or ''))
        try:
            if LEDS: LEDS.set_fx('alert', '00b4ff')  # landing flash
        except Exception: pass
    T['state'] = 'landed'; T.setdefault('landed_at', now)
def track_poll_once(T):
    with TRACK_LOCK:
        if not T.get('q'): return
        if T.get('when') and time.time() < T['when'] - 3600: return
        if T['state'] == 'sched': T['state'] = 'searching'
        codes = list(T['codes']); hexid = T.get('hex'); cs = T.get('cs')
    ac = None
    try:
        if hexid:
            ac = one_plane(hexid)
        if not ac:
            hits = []; many = not cs and codes[-1][:3] in PARTNERS and len(codes) > 1
            for code in ([cs] if cs else codes):
                c, b = _air_get(ADSBFI + 'v2/callsign/' + code, 'fi', 1.3)
                if c == 200:
                    a = next((a for a in _ac_list(b) if a.get('lat') is not None and a.get('lon') is not None), None)
                    if a:
                        hits.append((code, a))
                        if not many: break
            if hits:
                if many: code, ac = pick_far(hits, time.time() - (T['when'] - 3600 if T.get('when') else T.get('set', 0)))
                else: code, ac = hits[0]
                if ac: cs = code
    except Exception:
        return
    now = time.time()
    # the same flight number, still in the air from an earlier trip: not the one that was asked for
    if ac and T.get('when') and not T.get('hex') and ac.get('alt_baro') != 'ground' and now < T['when'] - 900: ac = None
    with TRACK_LOCK:
        if not T.get('q'): return
        if ac:
            first = not T.get('hex')
            T['hex'] = (ac.get('hex') or '').lower().lstrip('~'); T['cs'] = cs
            if codes[-1][:3] in PARTNERS and cs[:3] != codes[-1][:3]: T['brand'] = codes[-1][:3]   # sold as Delta, flown by a partner
            ground = ac.get('alt_baro') == 'ground'
            alt = 0 if ground else (ac.get('alt_baro') or ac.get('alt_geom') or 0)
            last = {'lat': ac['lat'], 'lon': ac['lon'], 'alt': alt, 'gs': ac.get('gs') or 0, 'trk': ac.get('track') or 0, 'vr': ac.get('baro_rate') or ac.get('geom_rate') or 0,
                    'ground': ground, 'type': ac.get('t') or '', 'reg': ac.get('r') or '', 't': now - (ac.get('seen_pos') or 0)}
            prev = T.get('last'); T['last'] = last; T['seen'] = now
            tl = T.setdefault('trail', [])   # every real position of the last minutes: the screen moves the plane only along these
            if not tl or (last['t'] - tl[-1][2] > 1 and (abs(last['lat'] - tl[-1][0]) + abs(last['lon'] - tl[-1][1]) > 2e-5 or last['t'] - tl[-1][2] > 20)): tl.append([round(last['lat'], 5), round(last['lon'], 5), round(last['t'], 1), round(last['trk'], 1)])
            while len(tl) > 120 or (len(tl) > 3 and tl[-1][2] - tl[0][2] > 900): tl.pop(0)
            pt = T.setdefault('path', [])   # where it has been, for the line on the map
            if not ground and (not pt or _mi(pt[-1][0], pt[-1][1], last['lat'], last['lon']) > (.5 if last['alt'] < 10000 else 2)): pt.append([round(last['lat'], 3), round(last['lon'], 3), round(last['t'])])
            if len(pt) > 600: del pt[1:-1:2]
            if first: _event(T, 'Found the plane' + (' at the gate' if ground else ''))
            if prev and prev.get('ground') and not ground and last['alt'] > 300: _event(T, 'Took off')
            if prev and T.get('state') == 'lost': _event(T, 'Back in range'); T['hist_at'] = 0
            w = where_words(last['lat'], last['lon'])
            if not ground and w:
                if now - T.get('where_at', 0) > 52: T['where'] = town_words(last['lat'], last['lon']) or w; T['where_at'] = now   # a new town about once a minute
                if w.startswith(('Over ', 'Near ')):
                    city = w.split(' ', 1)[1]
                    if city != T.get('lastcity'): T['lastcity'] = city; _event(T, 'Passing ' + city)
            # the plane has a new flight number: it is on its next trip
            fl = ''.join(ch for ch in str(ac.get('flight') or '').upper() if ch.isalnum())
            new = fl and prev and cs and fl != cs and not T.get('landed_at') and re.fullmatch(r'[A-Z]{3}\d{1,4}[A-Z]?', fl); again = new and T.get('newcs') == fl; T['newcs'] = fl if new else ''   # heard twice: one bad message is not enough
            if again: T['cs'] = fl; [T.pop(k, None) for k in ('sure', 'p0', 'back', 'rv', 'gnd')]; T['route'] = None; T['path'] = []; T['hist_at'] = 0; T['hist_n'] = 0; T.pop('brand', None) if fl[:3] != cs[:3] else None
            r = T.get('route'); landed = _leg_check(T, last, prev, now); d = (T.get('route') or {}).get('to')
            if landed:
                _landed(T, now)
            elif ground and not prev: T['state'] = 'gate'
            elif not ground:
                if T.get('when') and not T.get('jump'): T['jump'] = now   # a flight set up ahead of time took off: the screen goes to it
                T['state'] = 'air'
        else:
            l = T.get('last') or {}; d = (T.get('route') or {}).get('to') or {}
            if l and T.get('state') == 'air' and T.get('flew') and l['alt'] - (d.get('elev') or 0) < 2500 and l['vr'] < 300 and now - l['t'] > 60 and d.get('lat') is not None and _mi(l['lat'], l['lon'], d['lat'], d['lon']) < 8:   # very low at the airport and then quiet: it is down
                _landed(T, now)
            elif T.get('last') and T.get('state') in ('air',) and now - T.get('seen', 0) > 300:
                T['state'] = 'lost'; _event(T, 'Out of range of the plane trackers (often over the ocean)')
        need_route = False; L0 = dict(T.get('last') or {})
        if ac and T.get('cs') and L0 and not T.get('landed_at'):
            if L0['ground'] and not T.get('flew'): T['gnd'] = [L0['lat'], L0['lon']]
            r = T.get('route') or {}; f, d = r.get('from'), r.get('to'); fits = f and d and None not in (f.get('lat'), d.get('lat')) and route_fit(f, d, L0, T.get('gnd')) is not None
            need_route = not T.get('rv') or (not T.get('route') and now - T['rv'] > 60) or (not fits and not T.get('sure') and now - T['rv'] > 300)
            if need_route: T['rv'] = now
        hx, csx = T.get('hex'), T.get('cs')
        # stop following: 15 minutes after landing (the screen lets go of it after a minute and a half), or 20 hours after it was set
        if (T.get('landed_at') and now - T['landed_at'] > 900) or now - T.get('when', T.get('set', now)) > 20 * 3600 or (T.get('when') and not T.get('hex') and now > T['when'] + 8 * 3600):
            T.clear(); TRACKS[:] = [t for t in TRACKS if t]
        track_save()
    if need_route:
        try:
            route = pick_route(hx, csx, L0, T.get('gnd'))
            with TRACK_LOCK:
                if route and T.get('q') and T.get('cs') == csx:
                    ends = lambda r: {(r.get(k) or {}).get('code') for k in ('from', 'to')}
                    if not T.get('route') or ends(route) != ends(T['route']):   # the same two cities: the direction it already knows stays
                        T['route'] = route
                        for k in ('sure', 'p0', 'back', 'hist_at', 'hist_n'): T.pop(k, None)
                    track_save()
        except Exception:
            pass
def one_state(T, lite=False):
    with TRACK_LOCK: t = json.loads(json.dumps({k: v for k, v in T.items() if not (lite and k in ('path', 'trail'))}))
    if not t.get('q'): return None
    t['on'] = True; L = t.get('last'); r = t.get('route') or {}
    if L and r.get('from') and r.get('to') and r['from'].get('lat') is not None and r['to'].get('lat') is not None:
        a = _mi(r['from']['lat'], r['from']['lon'], L['lat'], L['lon']); b = _mi(L['lat'], L['lon'], r['to']['lat'], r['to']['lon'])
        t['flown'] = a; t['left'] = b; t['prog'] = 0 if L.get('ground') and t.get('state') != 'landed' else (100 if t.get('state') == 'landed' else round(100 * a / max(1, a + b)))
        mph = (L.get('gs') or 0) * 1.15078
        fa = fa_eta(t.get('cs')) if t.get('state') == 'air' and t.get('cs') else None
        if fa and fa.get('from') == r['to'].get('code') and fa.get('to') == r['from'].get('code') and fa.get('to') and not T.get('sure') and not T.get('landed_at'):   # FlightAware says it goes the other way
            with TRACK_LOCK: _turn_round(T); track_save()
        elif fa and _iso(fa.get('on')) and fa.get('to') in (None, '', r['to'].get('code')):
            t['eta'] = _iso(fa['on']); t['eta_src'] = 'FlightAware'
        elif t.get('state') == 'air' and mph > 60:
            alt = L.get('alt') or 0
            cruise = mph if alt >= 20000 else (max(mph, 500) if b > 300 else mph)  # just after takeoff the plane is still slow
            hours = max(0, b - 100) / cruise + min(b, 100) / min(max(mph, 180), 300)
            el = r['to'].get('elev')
            if b < 60 and isinstance(el, (int, float)): hours = max(hours, (alt - el) / 850 / 60)   # still high: it has to circle first
            t['eta'] = time.time() + hours * 3600
    elif L and t.get('cs') and t.get('state') == 'air' and not (r.get('to') and r['to'].get('lat') is not None):
        fa = fa_eta(t['cs'])
        if fa and fa.get('from') and fa.get('to'):
            def ap(c): return next(({'code': a[0], 'city': a[4], 'lat': a[2], 'lon': a[3]} for a in _airports() if c in (a[0], a[1])), None)
            f, d = ap(fa['from']), ap(fa['to'])
            if f and d:
                with TRACK_LOCK: T['route'] = {'from': f, 'to': d, 'airline': r.get('airline'), 'num': r.get('num') or ''}; track_save()
    t['now'] = time.time()
    # the last minutes: low, close and not climbing
    el = (r.get('to') or {}).get('elev'); el = el if isinstance(el, (int, float)) else 0; near = t.get('left', 999); on = False
    if t.get('state') == 'air' and L and T.get('flew') and (T.get('sure') or near < 20):
        up = L['alt'] - el; on = (near < 60 and up < 14000) if T.get('land_on') else (near < 45 and up < 11000 and L['vr'] < 300)   # once it is on, a small climb does not end it
    with TRACK_LOCK: T['land_on'] = on
    t['landing'] = on
    return t
def track_state(lite=False):
    with TRACK_LOCK: L = list(TRACKS)
    A = [t for t in (one_state(T, lite) for T in L if not T.get('when') or T.get('jump')) if t]
    A.sort(key=lambda t: (not t['landing'], {'air': 0, 'lost': 1, 'gate': 2, 'searching': 3}.get(t['state'], 4), -t['set']))
    out = dict(A[0]) if A else {'on': False}; out['now'] = time.time()
    out['all'] = A; out['jump'] = max([t.get('jump') or 0 for t in A] or [0])
    out['later'] = sorted(({'id': T['id'], 'q': T['q'], 'name': T.get('name', ''), 'when': T['when'], 'state': T['state']} for T in L if T.get('q') and T.get('when') and not T.get('jump')), key=lambda t: t['when'])
    return out
TRACK_NEAR = [0.0]
def track_loop():
    at = {}
    while True:
        now = time.time()
        with TRACK_LOCK: L = list(TRACKS)
        for T in L:
            i = T.get('id')
            if now < at.get(i, 0): continue
            try: track_poll_once(T); track_history(T)
            except Exception: pass
            l = T.get('last') or {}; low = T.get('state') == 'air' and (T.get('land_on') or time.time() - TRACK_NEAR[0] < 25)
            at[i] = time.time() + (5 if low and len(L) < 4 else 15)
        time.sleep(1.5)
try:
    _j = json.load(open(TRACK_FILE))
    for _t in (_j['list'] if 'list' in _j else [_j]):
        if _t.get('q'): _t.setdefault('id', os.urandom(4).hex()); _t.setdefault('name', ''); _t.setdefault('jump', _t.get('set', 0)); TRACKS.append(_t)
except Exception:
    pass

TRACK_PAGE = """<!DOCTYPE html><html><head><meta name=viewport content="width=device-width,initial-scale=1"><title>Follow a flight</title>
<style>body{font-family:Arial,sans-serif;background:#021d47;color:#fff;margin:0;padding:24px}h1{font-size:26px;margin:0 0 14px}
input{font-size:26px;padding:12px;width:100%;box-sizing:border-box;border-radius:8px;border:0;text-transform:uppercase}
button{font-size:22px;padding:14px 22px;border:0;border-radius:8px;margin:12px 8px 0 0;font-weight:bold}.go{background:#f47a2a;color:#fff}.stop{background:#fff;color:#021d47}
#st{margin-top:22px;font-size:20px;line-height:1.5;background:rgba(255,255,255,.08);padding:16px;border-radius:10px}small{color:#b9c6e4}</style></head><body>
<h1>Follow a flight on the jumbotron</h1>
<form method=post action="/track/set"><input name=q placeholder="Flight number, like B6 123" autocomplete=off autocapitalize=characters><br>
<input name=name maxlength=20 placeholder="Who is on it?" autocomplete=off style="text-transform:none;margin-top:10px"><br>
<button class=go>Follow this flight</button></form>
<form method=post action="/track/clear"><button class=stop>Stop following</button></form>
<div id=st>Loading...</div>
<p><small>Plane data: adsb.fi. The screen shows the flight whenever there's no Islanders game. If a flight isn't found, the airline may fly it under a partner's code: try the code shown on a flight-tracking site (like ENY4321).</small></p>
<script>async function u(){try{const t=await (await fetch('/track/state')).json();const e=document.getElementById('st');
if(!t.on){e.textContent='Not following a flight right now.';return}
const r=t.route||{},L=t.last;let s='<b>'+t.q+'</b> ('+(t.cs||'looking...')+')<br>';
s+=({searching:'Looking for the plane. It shows up once the plane turns on its tracker, usually at the gate or at takeoff.',gate:'At the gate',air:'In the air',lost:'Out of range of the plane trackers',landed:'Landed'}[t.state]||'')+'<br>';
if(r.from&&r.to)s+=r.from.code+' to '+r.to.code+(t.prog!=null?' &middot; '+t.prog+'% of the way':'')+'<br>';
if(t.where&&t.state!=='landed')s+=t.where+'<br>';if(t.eta)s+='Landing about '+new Date(t.eta*1000).toLocaleTimeString([], {hour:'numeric',minute:'2-digit'});
e.innerHTML=s}catch(x){}}u();setInterval(u,10000)</script></body></html>"""


# ---------- system check: can the Pi get an NHL goal video and the 3D replay data? ----------
CMD = {'id': 0, 'cmd': ''}
def _nm(v):
    if isinstance(v, dict): return v.get('default') or ''
    return v or ''
def touch_report():
    """Which kind of desktop the Pi runs and how the touch screen describes itself (one finger or several)."""
    lines = []
    st = os.environ.get('XDG_SESSION_TYPE') or ('wayland' if os.environ.get('WAYLAND_DISPLAY') else 'x11' if os.environ.get('DISPLAY') else 'unknown')
    lines.append('Desktop type: ' + st.upper())
    try:
        with open('/proc/bus/input/devices') as f: blocks = f.read().strip().split('\n\n')
    except Exception as e:
        return '\n'.join(lines + ['Could not read the input devices: ' + str(e)[:80]])
    found = 0
    for b in blocks:
        name = next((l.split('=', 1)[1].strip('"') for l in b.splitlines() if l.startswith('N: Name=')), '?')
        absb = next((l.split('=', 1)[1] for l in b.splitlines() if l.startswith('B: ABS=')), '')
        if not absb: continue
        try: bits = int(absb.replace(' ', ''), 16)
        except Exception: continue
        if not (bits & 1 and bits & 2): continue  # no X/Y position: not a screen or tablet
        multi = bool(bits >> 0x35 & 1 and bits >> 0x36 & 1)
        found += 1
        lines.append('%s: %s' % (name, 'reports SEVERAL fingers (multi-touch)' if multi else 'reports ONE finger only (acts like a mouse)'))
    if not found: lines.append('No touch screen found')
    if VSTAT.get('t'):
        d, t = int(VSTAT.get('d') or 0), int(VSTAT['t'])
        lines.append('Last goal video (%s, %sx%s): %d of %d pictures skipped%s' % (VSTAT.get('at', ''), VSTAT.get('w'), VSTAT.get('h'), d, t, ' - smooth' if t and d * 50 < t else ' - choppy'))
    else: lines.append('No goal video played since the Pi started')
    return '\n'.join(lines)

PROBLEM_LOG = os.path.join(HERE, 'problems.log')  # survives restarts; newest at the bottom
NETSTATE = {'nhl_ok': 0}
def problem(text):
    line = time.strftime('%a %I:%M:%S %p') + '  ' + ''.join(c for c in str(text) if c.isprintable())[:300]
    try:
        old = open(PROBLEM_LOG).read().splitlines()[-199:] if os.path.isfile(PROBLEM_LOG) else []
        if old and old[-1][17:] == line[17:]: return  # same problem again right away: once is enough
        with open(PROBLEM_LOG, 'w') as f: f.write('\n'.join(old + [line]) + '\n')
    except Exception: pass
def net_reason(e):
    import socket
    if isinstance(e, urllib.error.HTTPError): return 'it answered %d (%s)' % (e.code, 'too many requests' if e.code == 429 else 'refused' if e.code == 403 else 'server problem' if e.code >= 500 else 'not found' if e.code == 404 else 'error')
    r = getattr(e, 'reason', e)
    if isinstance(r, socket.gaierror): return 'no internet (could not look up the NHL address)'
    if isinstance(r, (socket.timeout, TimeoutError)) or 'timed out' in str(r): return 'the NHL took too long to answer'
    return 'no connection (%s)' % str(r)[:80]
def net_report():
    import socket
    out = []
    try:
        ssid = os.popen('iwgetid -r 2>/dev/null').read().strip()
        q = [l for l in open('/proc/net/wireless').read().splitlines()[2:] if l.strip()]
        lvl = q[0].split()[3].rstrip('.') if q else ''
        out.append('Wi-Fi: ' + (ssid or 'not connected (or wired)') + (('  ·  signal ' + lvl + ' dBm') if lvl else ''))
    except Exception: out.append('Wi-Fi: could not read')
    for name, url in (('NHL', NHL + 'club-schedule-season/NYI/now'), ('Plane data', ADSBFI + 'v2/callsign/JBU1'), ('GitHub (updates)', 'https://api.github.com/repositories/' + str(REPO_ID))):
        t0 = time.time()
        try:
            urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (KannerKreationsJumbotron/7)'}), timeout=10).read(200)
            out.append('%s: OK (%.1f s)' % (name, time.time() - t0))
        except Exception as e:
            out.append('%s: FAILED - %s' % (name, net_reason(e)))
    out.append(power_text())
    ok = NETSTATE.get('nhl_ok') or 0
    out.append('Screen last got NHL data: ' + (time.strftime('%a %I:%M %p', time.localtime(ok)) if ok else 'not since the Pi started'))
    try: lines = open(PROBLEM_LOG).read().splitlines()[-25:]
    except Exception: lines = []
    out.append('')
    out.append('Recent problems (newest last):' if lines else 'No problems written down.')
    out += lines
    return '\n'.join(out)

def check_run():
    steps = []; out = {'steps': steps}
    try:
        sched = json.loads(fetch(NHL + 'club-schedule-season/NYI/now', 600)[0])
        done = [g for g in sched.get('games', []) if g.get('gameState') in ('OFF', 'FINAL') and g.get('gameType') in (2, 3)]  # regular season + playoffs, no preseason
        done.sort(key=lambda g: g.get('startTimeUTC', ''), reverse=True)
        steps.append({'ok': True, 'txt': 'Reached the NHL schedule (%d games played this season)' % len(done)})
    except Exception as e:
        steps.append({'ok': False, 'txt': 'Could not reach the NHL schedule: %s' % str(e)[:80]}); return out
    goal = None
    for g in done[:6]:
        try: L = json.loads(fetch(NHL + 'gamecenter/%s/landing' % g['id'], 600)[0])
        except Exception: continue
        a = (L.get('awayTeam') or {}).get('abbrev'); h = (L.get('homeTeam') or {}).get('abbrev')
        for per in reversed((L.get('summary') or {}).get('scoring') or []):
            pd = per.get('periodDescriptor') or {}
            for gl in reversed(per.get('goals') or []):
                if _nm(gl.get('teamAbbrev')) == 'NYI' and (gl.get('highlightClip') or gl.get('discreteClip')):
                    nmv = ((_nm(gl.get('firstName')) + ' ') if _nm(gl.get('firstName')) else '') + _nm(gl.get('lastName'))
                    when = ('OT' if pd.get('periodType') == 'OT' else 'SO' if pd.get('periodType') == 'SO' else {1: '1ST', 2: '2ND', 3: '3RD'}.get(pd.get('number'), '')) + '  ·  ' + str(gl.get('timeInPeriod') or '')
                    ast = [(_nm(x.get('firstName'))[:1] + '. ' + _nm(x.get('lastName'))).upper() + (' (%s)' % x.get('assistsToDate') if x.get('assistsToDate') is not None else '') for x in (gl.get('assists') or [])]
                    SHOTS = {'wrist': 'WRIST SHOT', 'snap': 'SNAP SHOT', 'slap': 'SLAP SHOT', 'backhand': 'BACKHAND', 'tip-in': 'TIP-IN', 'deflected': 'DEFLECTION', 'wrap-around': 'WRAP-AROUND'}
                    info = {'pid': str(gl.get('playerId') or ''), 'team': 'NYI', 'first': _nm(gl.get('firstName')).upper(), 'last': _nm(gl.get('lastName')).upper(), 'num': '', 'n': gl.get('goalsToDate') or '',
                            'a1': ast[0] if ast else 'UNASSISTED', 'a2': ast[1] if len(ast) > 1 else '', 'how': SHOTS.get(gl.get('shotType'), ''), 'per': when.split('  ·  ')[0], 'time': str(gl.get('timeInPeriod') or '')}
                    goal = {'clip': str(gl.get('highlightClip') or gl.get('discreteClip')), 'team': 'NYI', 'name': nmv.upper(), 'when': when, 'info': info,
                            'score': '%s %s   ·   %s %s' % (a, gl.get('awayScore', ''), h, gl.get('homeScore', '')), 'ppt': gl.get('pptReplayUrl') or '', 'date': g.get('gameDate', ''), 'vs': h if a == 'NYI' else a}
                    break
            if goal: break
        if goal: break
    if not goal:
        steps.append({'ok': False, 'txt': 'No Islanders goal with a video in the last 6 games'}); return out
    steps.append({'ok': True, 'txt': 'Found %s goal vs %s (%s)' % (goal['name'].title(), goal['vs'], goal['date'])})
    out['goal'] = goal
    try:
        ci = json.loads(clip_info(goal['clip']))
        steps.append({'ok': True, 'txt': 'Got the goal video address (%d seconds long)' % round(ci.get('seconds') or 0)})
        try:
            req = urllib.request.Request(ci['mp4'], headers={'User-Agent': 'Mozilla/5.0', 'Range': 'bytes=0-65535'})
            with urllib.request.urlopen(req, timeout=12) as r: n = len(r.read()); ct = r.headers.get('Content-Type', '')
            steps.append({'ok': n > 1000, 'txt': 'Downloaded the start of the video file (%s)' % (ct or 'video')})
        except Exception as e:
            steps.append({'ok': False, 'txt': 'Could not download the video file: %s' % str(e)[:70]})
    except Exception as e:
        steps.append({'ok': False, 'txt': 'Could not get the goal video: %s' % str(e)[:80]})
    if goal['ppt'] and (urllib.parse.urlparse(goal['ppt']).hostname or '') in PPT_HOSTS:
        try:
            b = fetch(goal['ppt'], 3600, referer='https://www.nhl.com/')[0]; json.loads(b)
            try:
                with open(os.path.join(HERE, 'check_replay.json'), 'wb') as f: f.write(b)  # kept so it can be sent for a closer look
            except OSError: pass
            steps.append({'ok': True, 'txt': 'Downloaded the 3D replay data'}); out['ppt'] = goal['ppt']
        except Exception as e:
            steps.append({'ok': False, 'txt': 'Could not download the 3D replay data: %s' % str(e)[:60]})
    else:
        steps.append({'ok': False, 'txt': 'The NHL has no 3D replay for that goal'})
    return out

CHECK_PAGE = """<!DOCTYPE html><html><head><meta name=viewport content="width=device-width,initial-scale=1"><title>Jumbotron check</title>
<style>body{font-family:Arial,sans-serif;background:#021d47;color:#fff;margin:0;padding:24px}h1{font-size:26px}.s{font-size:20px;margin:10px 0;padding:12px;border-radius:8px;background:rgba(255,255,255,.08)}
button{font-size:22px;padding:14px 22px;border:0;border-radius:8px;background:#f47a2a;color:#fff;font-weight:bold;margin-top:16px}</style></head><body>
<h1>Jumbotron check: NHL goal video + 3D replay</h1><div id=r>Checking... (about 10 seconds)</div>
<button onclick="fetch('/cmd/check',{method:'POST'}).then(()=>{this.textContent='Playing on the jumbotron now'})">Play it on the jumbotron</button>
<script>fetch('/check/run').then(r=>r.json()).then(j=>{document.getElementById('r').innerHTML=(j.steps||[]).map(s=>'<div class=s>'+(s.ok?'&#9989; ':'&#10060; ')+s.txt+'</div>').join('')+
'<p style="font-size:16px;color:#b9c6e4">The last step, building the 3D replay, happens on the jumbotron screen: tap the button to see it.</p>'+(j.ppt?'<p><a style="color:#ffd08a;font-size:18px" href="/check/replay">Download the 3D replay data</a> <span style="color:#b9c6e4;font-size:16px">(send this file to Claude if the replay looks wrong)</span></p>':'')}).catch(e=>{document.getElementById('r').textContent='The jumbotron did not answer.'})</script></body></html>"""


# ---------- control page for the Pi itself (no typing on the small screen): restart, turn on remote access ----------
import subprocess, re, shutil
def _run(cmd, t=25):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=t)
        return r.returncode, (r.stdout + r.stderr).strip()
    except FileNotFoundError: return 127, 'not installed on this Pi'
    except subprocess.TimeoutExpired: return 124, 'took too long'
    except Exception as e: return 1, str(e)
SIGNIN = {'proc': None}
LIGHTS = {'busy': False, 'log': '', 'ok': None}
def lights_setup():
    try:
        r = subprocess.Popen(['sudo', '-n', 'bash', os.path.join(HERE, 'lights_setup.sh')], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in r.stdout: LIGHTS['log'] = (LIGHTS['log'] + line)[-1500:]
        LIGHTS['ok'] = r.wait() == 0 and 'SETUP DONE' in LIGHTS['log']
    except Exception as e: LIGHTS['ok'] = False; LIGHTS['log'] += str(e)
    if not LIGHTS['ok']: problem('light setup failed: ' + LIGHTS['log'][-200:])
    LIGHTS['busy'] = False
def _pin(*a):
    # pinctrl works for the desktop user on Raspberry Pi OS; raspi-gpio is the older name
    for tool in ('pinctrl', 'raspi-gpio'):
        c, o = _run([tool, *a], 5)
        if c != 127: return c, o
    return 127, 'no pin tool on this Pi'
def lights_check():
    out = ['LIGHT CHECK ' + time.strftime('%a %I:%M:%S %p') + ' version ' + version()]
    c, o = _run(['systemctl', 'show', 'jumbo-lights', '-p', 'ActiveState,SubState,NRestarts,ExecMainStatus,ActiveEnterTimestamp'], 5); out.append('Program: ' + ' '.join(o.split('\n')))
    c, before = _pin('get', '18'); out.append('Pin before: ' + before)
    reads = [1 if '| hi' in _pin('get', '18')[1] or 'level=1' in _pin('get', '18')[1] else 0 for _ in range(60)]
    out.append('Signal seen high: %d of 60 looks' % sum(reads))
    try: mods = open('/proc/modules').read()
    except Exception: mods = ''
    out.append('Headphone sound driver loaded: ' + ('YES' if 'snd_bcm2835' in mods else 'no'))
    try: out.append('Board: ' + open('/proc/device-tree/model').read().strip('\0 \n') + ' / ' + os.uname().release)
    except Exception: pass
    if LEDS: out.append('Settings: %s, showing %s' % (json.dumps(LEDS.CFG), LEDS.STATE['fx']))
    c, o = _run(['journalctl', '-u', 'jumbo-lights', '-n', '12', '--no-pager', '-o', 'cat'], 8); out.append('Last messages:\n' + (o or 'none')[-900:])
    out.append(power_text())
    return '\n'.join(out)
BLINK = {'busy': False}
def lights_blink():
    # takes the pin away from the light signal for 20 seconds: 1 second on, 1 second off. Then gives it back.
    if BLINK['busy']: return 'Already blinking.'
    c, o = _pin('set', '18', 'op', 'dl')
    if c != 0: return 'The Pi did not allow it: ' + o
    BLINK['busy'] = True
    def go():
        try:
            for i in range(10):
                _pin('set', '18', 'op', 'dh'); time.sleep(1); _pin('set', '18', 'op', 'dl'); time.sleep(1)
        finally: _pin('set', '18', 'a5'); BLINK['busy'] = False
    threading.Thread(target=go, daemon=True).start()
    return 'Blinking now. For 20 seconds the tiny IO18 light on the board should go 1 second ON, 1 second OFF. The strip stays dark during this.'
def lights_state():
    if not LEDS: return {'msg': 'The light file did not load.', 'ready': False}
    c, o = _run(['systemctl', 'is-active', 'jumbo-lights'], 5)
    d = {'total': LEDS.total(), 'ready': LEDS.ready(), 'running': c == 0, 'busy': LIGHTS['busy'], 'on': LEDS.CFG['on'], 'fx': LEDS.STATE['fx'], 'orange': LEDS.CFG['orange'], 'blue': LEDS.CFG['blue'], 'glow': LEDS.CFG['glow'], 'late': LEDS.CFG['late'], 'planes': LEDS.CFG['planes']}
    last = LIGHTS['log'].strip().split('\n')[-1]
    if LIGHTS['busy']: d['msg'] = 'Working… ' + last
    elif LIGHTS['ok'] is False: d['msg'] = 'Setup did NOT work. Send this to Claude:\n' + LIGHTS['log'][-900:]
    elif LIGHTS['ok']: d['msg'] = '✔ Setup is done. Now restart the Pi (Updates, on the side, then Restart).'
    elif not d['ready']: d['msg'] = 'The lights are not set up yet.'
    elif not d['running']: d['msg'] = 'Set up, but the light program is not running. Restart the Pi. If it still says this, tell Claude.'
    else: d['msg'] = '✔ The light program is running.'
    return d
def admin_connect():
    out = []
    if not shutil.which('rpi-connect'):
        return {'ok': False, 'msg': 'Raspberry Pi Connect is not installed on this Pi.'}
    c, o = _run(['rpi-connect', 'on']); out.append('Turn on: ' + (o or 'done'))
    c2, o2 = _run(['loginctl', 'enable-linger']); out.append('Keep running after restart: ' + ('done' if c2 == 0 else o2))
    c3, o3 = _run(['rpi-connect', 'status'], 15)
    if 'signed in: yes' in o3.lower():
        return {'ok': True, 'msg': 'This Pi is already linked to your Raspberry Pi ID. Go to connect.raspberrypi.com on your computer.', 'log': out + [o3]}
    try:
        p = subprocess.Popen(['rpi-connect', 'signin'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        SIGNIN['proc'] = p; url = None; t0 = time.time(); seen = []
        while time.time() - t0 < 25:
            line = p.stdout.readline()
            if not line:
                if p.poll() is not None: break
                continue
            seen.append(line.strip()); m = re.search(r'https://connect\.raspberrypi\.com/\S+', line)
            if m: url = m.group(0); break
        if url: return {'ok': True, 'url': url, 'msg': 'Open this link on your computer and sign in with your Raspberry Pi ID.', 'log': out}
        return {'ok': False, 'msg': 'No sign-in link came back.', 'log': out + seen}
    except Exception as e:
        return {'ok': False, 'msg': str(e), 'log': out}

ADMIN_PAGE = """<!DOCTYPE html><html><head><meta name=viewport content="width=device-width,initial-scale=1"><title>Jumbotron controls</title>
<style>body{font-family:Arial,sans-serif;background:#021d47;color:#fff;margin:0;padding:24px;max-width:760px}h1{font-size:26px}h2{font-size:20px;margin-top:28px}
button{font-size:20px;padding:14px 22px;border:0;border-radius:8px;background:#f47a2a;color:#fff;font-weight:bold;margin:6px 8px 6px 0}
.o{font-size:18px;line-height:1.5;background:rgba(255,255,255,.08);padding:14px;border-radius:8px;margin-top:10px;white-space:pre-wrap}a{color:#ffd08a}</style></head><body>
<h1>Jumbotron controls</h1><p>Version __V__</p>
<h2>Restart the Pi</h2><button onclick="if(confirm('Restart the jumbotron Pi now? The screen goes dark for about a minute.'))post('/admin/reboot','r')">Restart</button><div class=o id=r style="display:none"></div>
<h2>Remote access (Raspberry Pi Connect)</h2><p>Lets you see and control the Pi's screen from any computer, even away from home. You'll need a free Raspberry Pi ID.</p>
<button onclick="post('/admin/connect','c')">Set it up</button><button style="background:#0a5aa8" onclick="get('/admin/status','c')">Check status</button><div class=o id=c style="display:none"></div>
<h2>Other pages</h2><p><a href="/update">Update</a> &middot; <a href="/check">Video + 3D replay check</a> &middot; <a href="/track">Follow a flight</a></p>
<script>function show(id,t){const e=document.getElementById(id);e.style.display='block';e.innerHTML=t}
async function post(u,id){show(id,'Working...');try{const j=await (await fetch(u,{method:'POST'})).json();show(id,(j.msg||'')+(j.url?'<br><br><a target=_blank href="'+j.url+'">'+j.url+'</a>':'')+(j.log?'<br><br><small>'+j.log.join('<br>')+'</small>':''))}catch(e){show(id,'Sent. If the Pi is restarting, this page stops answering for a minute.')}}
async function get(u,id){show(id,'Checking...');try{const j=await (await fetch(u)).json();show(id,j.msg)}catch(e){show(id,'No answer.')}}</script></body></html>"""


# ---------- one control page for phones and computers, behind an access code that only the owner sets ----------
import hashlib, hmac, secrets, socket
AUTH_FILE = os.path.join(HERE, 'access.json')
def _auth():
    try: return json.load(open(AUTH_FILE))
    except Exception: return {}
def _save_auth(a):
    try:
        with open(AUTH_FILE, 'w') as f: json.dump(a, f)
        os.chmod(AUTH_FILE, 0o600)
    except OSError: pass
def _hash(code, salt): return hashlib.pbkdf2_hmac('sha256', code.encode(), bytes.fromhex(salt), 200000).hex()
def nice_address():
    try: host = socket.gethostname().split('.')[0]
    except Exception: host = ''
    return ('http://%s.local:8765' % host) if host else ''
WX_FILE = os.path.join(os.path.expanduser('~'), '.jumbotron-weather-speed.json')
# ---- the picture size the Pi sends to the screen. His screen has 1024 x 600 dots, but the Pi was drawing 1920 x 1080,
# more than three times the work. A new size is only kept after somebody taps "Yes" on the screen itself; otherwise it goes back by itself
SCREEN_FILE = os.path.join(os.path.expanduser('~'), '.jumbotron-screen.json')
SCREEN = {'old': None, 'timer': None, 'out': None}
def _wl(*a):
    e = dict(os.environ); e.setdefault('XDG_RUNTIME_DIR', '/run/user/%d' % os.getuid())
    if not e.get('WAYLAND_DISPLAY'):
        try: e['WAYLAND_DISPLAY'] = sorted(n for n in os.listdir(e['XDG_RUNTIME_DIR']) if re.fullmatch(r'wayland-\d+', n))[0]
        except Exception: pass
    try: r = subprocess.run(['wlr-randr', *a], capture_output=True, text=True, timeout=12, env=e)
    except FileNotFoundError: raise RuntimeError('this Pi has no wlr-randr program')
    if r.returncode: raise RuntimeError((r.stderr or r.stdout or 'no reason given').strip()[:200])
    return r.stdout
def screen_info():
    out = None; modes = []; cur = None
    for l in _wl().splitlines():
        if l and not l[0].isspace():
            if out and cur: break
            out = l.split()[0]; modes = []; cur = None
        m = re.match(r'\s+(\d+)x(\d+) px, ([\d.]+) Hz', l)
        if m:
            q = '%sx%s@%s' % m.groups(); modes.append(q)
            if 'current' in l: cur = q
    if not out: raise RuntimeError('no screen was found')
    return out, modes, cur
def screen_apply(size):
    out, modes, cur = screen_info(); hit = [m for m in modes if m == size] or [m for m in modes if m.split('@')[0] == size.split('@')[0]]
    if hit: _wl('--output', out, '--mode', hit[0] + 'Hz')
    else: _wl('--output', out, '--custom-mode', size.split('@')[0] + '@' + (size.split('@') + ['60'])[1] + 'Hz')
    return cur
def screen_back():
    if SCREEN['timer']: SCREEN['timer'].cancel(); SCREEN['timer'] = None
    if SCREEN['old']:
        o, SCREEN['old'] = SCREEN['old'], None; screen_apply(o)
def screen_try(size='1024x600', secs=25):
    if SCREEN['old']: screen_back()
    cur = screen_info()[2]
    if cur and cur.split('@')[0] == size: return {'ok': True, 'same': True}
    screen_apply(size); SCREEN['old'] = cur or '1920x1080@60'
    def undo():
        try: screen_back()
        except Exception as e: problem('the old screen size did not come back: %s' % e)
    SCREEN['timer'] = threading.Timer(secs, undo); SCREEN['timer'].daemon = True; SCREEN['timer'].start(); return {'ok': True, 'secs': secs}
def screen_keep(size='1024x600'):
    if not SCREEN['old']: return False
    SCREEN['timer'].cancel(); SCREEN['timer'] = None
    with open(SCREEN_FILE, 'w') as f: json.dump({'size': size, 'old': SCREEN['old']}, f)
    SCREEN['old'] = None; return True
def screen_undo():
    if SCREEN['old']: screen_back(); return 'Back to the old size.'
    try: a = json.load(open(SCREEN_FILE))
    except Exception: return 'The size was never changed.'
    screen_apply(a.get('old') or '1920x1080@60'); os.remove(SCREEN_FILE); return 'Back to the old size.'
def screen_boot():
    try: a = json.load(open(SCREEN_FILE))
    except Exception: return
    for i in range(15):
        try: screen_apply(a['size']); return
        except Exception as e: err = e; time.sleep(2)
    problem('the screen size could not be set at the start: %s' % err)
def wx_report():
    try: r = json.load(open(WX_FILE))
    except Exception: return {'at': 0, 'msg': 'Not run yet.'}
    if r.get('err'): return {'at': r['at'], 'msg': str(r['err'])}
    out = [('SMOOTH VIDEO TEST ' if 'films' in r else 'WEATHER SPEED TEST ') + time.strftime('%a %b %d, %I:%M %p', time.localtime(r['at'])) + ', version ' + version(), 'Graphics: ' + str(r.get('gpu')), 'Screen: ' + str(r.get('size'))]
    for q in r.get('films', []): out.append('%s, %s: %s of %s pictures shown, longest stop %s seconds' % (q['s'], q['m'], q['got'], q['of'], q['gap']))
    if r.get('note'): out.append(str(r['note']))
    for q in r.get('runs', []): out.append('%s, %s: %s pictures a second (slowest moments %s)' % (q['q'], q['m'], q['fps'], q['low']))
    if POWER:
        try: out.append(power_text())
        except Exception: pass
    return {'at': r['at'], 'msg': '\n'.join(out)}
LOGIN_FAILS = {'n': 0, 'until': 0}
# ---- the screen lock: off unless he turns it on. The number code is kept hashed, on the Pi only, outside the update folder
LOCK_FILE = os.path.join(os.path.expanduser('~'), '.jumbotron-lock.json')
LOCK_FAILS = {'n': 0, 'until': 0}
def _lock():
    try: return json.load(open(LOCK_FILE))
    except Exception: return {}
def _save_lock(a):
    t = LOCK_FILE + '.tmp'
    with open(t, 'w') as f: json.dump(a, f)
    os.chmod(t, 0o600); os.replace(t, LOCK_FILE)
def lock_state(**k):
    a = _lock(); k.update(on=bool(a.get('on') and a.get('hash')), set=bool(a.get('hash'))); return k
def lock_try(code):     # '' when the code is right, otherwise what to tell him
    a = _lock()
    if time.time() < LOCK_FAILS['until']: return 'Too many wrong tries. Wait a minute.'
    if a.get('hash') and hmac.compare_digest(_hash(code, a['salt']), a['hash']): LOCK_FAILS['n'] = 0; return ''
    LOCK_FAILS['n'] += 1
    if LOCK_FAILS['n'] >= 5: LOCK_FAILS['n'] = 0; LOCK_FAILS['until'] = time.time() + 60; return 'Too many wrong tries. Wait a minute.'
    return 'Wrong code'
def lock_do(what, f):
    a = _lock(); code = str(f.get('code') or '')
    if what == 'on':
        if not a.get('hash'): return lock_state(err='Make a lock code first.')
        a['on'] = True; _save_lock(a); return lock_state()
    if what == 'off':
        e = lock_try(code)
        if e: return lock_state(err=e)
        a['on'] = False; _save_lock(a); return lock_state()
    if what == 'new':      # made on the jumbotron itself: the first code is free, changing it needs the old one
        if not (code.isascii() and code.isdigit() and 4 <= len(code) <= 8): return lock_state(err='Use 4 to 8 numbers.')
        if a.get('hash'):
            e = lock_try(str(f.get('old') or ''))
            if e: return lock_state(err=e)
        salt = secrets.token_hex(16); _save_lock({'salt': salt, 'hash': _hash(code, salt), 'on': bool(a.get('on'))})
        return lock_state(ok='Lock code saved.')
    if what == 'check':
        e = lock_try(code); return lock_state(err=e) if e else lock_state()
    if what == 'code':     # from the control page: needs that page's own access code, for when the lock code is forgotten
        h = _auth()
        if time.time() < LOGIN_FAILS['until']: return lock_state(err='Too many wrong tries. Wait a minute.')
        if not h.get('hash') or not hmac.compare_digest(_hash(str(f.get('access') or ''), h['salt']), h['hash']):
            LOGIN_FAILS['n'] += 1
            if LOGIN_FAILS['n'] >= 5: LOGIN_FAILS['n'] = 0; LOGIN_FAILS['until'] = time.time() + 60
            return lock_state(err='That is not the access code you sign in to this page with.')
        LOGIN_FAILS['n'] = 0
        if not (code.isascii() and code.isdigit() and 4 <= len(code) <= 8): return lock_state(err='Use 4 to 8 numbers.')
        salt = secrets.token_hex(16); _save_lock({'salt': salt, 'hash': _hash(code, salt), 'on': bool(a.get('on'))}); LOCK_FAILS.update(n=0, until=0)
        return lock_state(ok='Lock code saved.')

HUB_LOGIN = """<!DOCTYPE html><html><head><meta name=viewport content="width=device-width,initial-scale=1"><meta charset=utf-8><title>Jumbotron</title>
<style>body{font-family:Arial,sans-serif;background:#021d47;color:#fff;margin:0;padding:30px;max-width:460px}h1{font-size:28px}
input{font-size:24px;padding:12px;width:100%;box-sizing:border-box;border-radius:8px;border:0;margin:8px 0}button{font-size:22px;padding:14px 26px;border:0;border-radius:8px;background:#f47a2a;color:#fff;font-weight:bold;margin-top:8px}
.m{color:#ffb4b4;margin-top:12px;font-size:18px}p{font-size:18px;line-height:1.5;color:#cfe0ff}</style></head><body>
<h1>Jumbotron controls</h1>__BODY__</body></html>"""
HUB_SETUP_BODY = """<p>First time here: make up an access code. Anyone who wants to use these controls will need it. At least 4 characters.</p>
<form method=post action="/auth/set"><input type=password name=code placeholder="New access code" autocomplete=new-password><input type=password name=code2 placeholder="Type it again" autocomplete=new-password><button>Save code</button></form><div class=m>__MSG__</div>"""
HUB_LOGIN_BODY = """<form method=post action="/auth/login"><input type=password name=code placeholder="Access code" autocomplete=current-password autofocus><button>Open</button></form><div class=m>__MSG__</div>
<p style="font-size:15px;color:#8fa3c9">Forgot it? On the jumbotron, tap the screen once and tap <b>Reset control code</b>.</p>"""

HUB_PAGE = """<!DOCTYPE html><html lang=en><head><meta name=viewport content="width=device-width,initial-scale=1"><meta charset=utf-8><title>Jumbotron controls</title>
<style>*{box-sizing:border-box}body{font:17px/1.5 Arial,Helvetica,sans-serif;background:#021a42;color:#fff;margin:0;padding-bottom:80px}a{color:#ffb98a}
#top{position:fixed;left:0;top:0;bottom:0;width:230px;background:#01122f;padding:22px 14px;overflow:auto}#top h1{font-size:21px;margin:0 8px 2px}#st{display:block;margin:0 8px 18px;font-size:14px;color:#a9bbdd}
nav button{display:block;width:100%;text-align:left;margin:0 0 4px;padding:12px 14px;font-size:18px;background:none;border-radius:8px;color:#d5e0f6}nav button:hover{background:#0a2c62}nav button[aria-current=true]{background:#f47a2a;color:#1a0c02}
main{margin-left:230px;padding:26px 32px;max-width:900px}section{display:none}section.on{display:block}h2{font-size:28px;line-height:1.2;margin:0 0 6px}.sub{margin:0 0 18px;color:#b9c8e6}
.card{background:#0a2857;border-radius:12px;padding:18px 20px;margin:0 0 16px}h3{font-size:19px;margin:0 0 6px}.card p{margin:0 0 10px;color:#b9c8e6;font-size:16px}
button,.btn,.pick{font:700 17px Arial,Helvetica,sans-serif;padding:11px 16px;border:0;border-radius:8px;background:#1d5cab;color:#fff;margin:4px 8px 4px 0;cursor:pointer;display:inline-block;text-decoration:none;min-height:44px}
button:hover,.btn:hover,.pick:hover{filter:brightness(1.15)}.p{background:#f47a2a;color:#1a0c02}.stop{background:none;box-shadow:inset 0 0 0 2px #6f8fc4}:focus-visible{outline:3px solid #ffd08a;outline-offset:2px}
input[type=text],input[type=password]{font-size:18px;padding:10px 12px;border-radius:8px;border:0;margin:4px 8px 4px 0;max-width:100%;text-transform:uppercase}input[type=password],input.key{text-transform:none}input[type=file]{font-size:16px;margin:6px 8px 6px 0;max-width:100%}.pick input{position:absolute;opacity:0;width:1px;height:1px}.pick:focus-within{outline:3px solid #ffd08a}
.o{white-space:pre-wrap;user-select:text;overflow-wrap:anywhere;margin:8px 0}.o:empty{display:none}.hint{color:#b9c8e6;font-size:16px}
.row,.snd{display:flex;flex-wrap:wrap;gap:6px 16px;align-items:center;justify-content:space-between;padding:12px 0;border-top:1px solid #1c437f}.snd:first-child{border-top:0;padding-top:0}.lab{flex:1 1 210px}.lab span{display:block;color:#b9c8e6;font-size:15px}.lab i{font-style:normal;color:#fff}
.cdn input{text-transform:none}input[type=date]{font-size:18px;padding:10px 12px;border-radius:8px;border:0;margin:4px 8px 12px 0}.sw button{display:flex;align-items:center;gap:8px}.sw i{width:20px;height:20px;border-radius:5px;box-shadow:0 0 0 2px #fff}.seg{display:flex;flex-wrap:wrap;gap:4px}.seg button{margin:0;background:#123c78}.seg button.on{background:#f47a2a;color:#1a0c02}.tabs{display:flex;gap:6px;margin:6px 0 16px;flex-wrap:wrap}.tabs button{margin:0;background:#0a2857}.tabs button.on{background:#fff;color:#021a42}
.cdu{display:grid;gap:6px;margin:4px 0 14px;max-width:620px}.cdu button{margin:0;background:#123c78;text-align:left;display:block;padding:10px 14px}.cdu button b{display:block;font-size:18px}.cdu button span{display:block;font-weight:400;font-size:14px;opacity:.8;margin-top:2px}.cdu button.on{background:#f47a2a;color:#1a0c02}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 12px}.chips button{margin:0;background:#123c78;min-width:52px}.chips button.on{background:#f47a2a;color:#1a0c02}.chips button:disabled{opacity:.5;cursor:default}input[type=time]{font-size:18px;padding:10px 12px;border-radius:8px;border:0;margin:4px 8px 12px 0}.cap{font-weight:700;margin:6px 0 2px}details{border-top:1px solid #1c437f;padding:10px 0}summary{cursor:pointer;font-weight:700;padding:6px 0}[data-p]{display:none}[data-p].on{display:block}
@media(max-width:800px){#top{position:sticky;width:auto;bottom:auto;padding:10px 10px 6px;z-index:5}#top h1{display:inline;font-size:18px;margin:0 8px 0 4px}#st{display:inline;margin:0}nav{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;margin-top:8px}nav button{margin:0;text-align:center;font-size:14px;padding:8px 2px;min-height:42px;background:#0a2857}main{margin:0;padding:18px 14px}h2{font-size:24px}.card{padding:16px 14px}}</style></head><body>
<div id=top><h1>Jumbotron controls</h1><span id=st>Version __V__</span><nav><button data-s=screen onclick="go('screen')">Screen</button><button data-s=tour onclick="go('tour')">The Showroom</button><button data-s=test onclick="go('test')">Test</button><button data-s=lights onclick="go('lights')">Lights</button><button data-s=sound onclick="go('sound')">Sound</button><button data-s=sched onclick="go('sched')">Schedule</button><button data-s=count onclick="go('count')">Countdowns</button><button data-s=shabbos onclick="go('shabbos')">Shabbos</button><button data-s=planes onclick="go('planes')">Planes</button><button data-s=weather onclick="go('weather')">Weather</button><button data-s=diag onclick="go('diag')">Diagnostics</button><button data-s=update onclick="go('update')">Updates</button></nav></div>
<main><section id=s-screen><h2>Screen</h2><p class=sub>What the jumbotron is showing, and who can touch it.</p><div class=card><h3>Put something on the screen</h3><p>What you pick stays on until you pick something else. An Islanders game still takes over 1 hour before, and the Kosel still opens for Shabbos. After that, your pick comes back.</p><button class="" onclick="cmd('planes')">Planes</button><button class="" onclick="cmd('weather')">Weather</button><button class="" onclick="cmd('kosel')">The Kosel</button><button class="" onclick="cmd('hockey')">Hockey</button><button class="" onclick="cmd('turns')">Take turns</button><button class="" onclick="cmd('credits')">Credits</button><button class="stop" onclick="cmd('stop')">Stop</button></div><div class=card><h3>Night mode</h3><button class="" onclick="cmd('night_on')">On</button><button class="" onclick="cmd('night_off')">Off</button></div><div class=card><h3>Screen lock</h3><p>While it's locked, touching the jumbotron does nothing without the code. Games and Shabbos still switch the screen, and this page still works.</p><div class=o id=lk>Checking…</div><div id=lk1><button class=p onclick="lock('on')">Lock the screen</button></div>
<div id=lk2 style="display:none"><input type=password inputmode=numeric id=lkc placeholder="Lock code" autocomplete=off size=12><button class=p onclick="lock('off',{code:$('lkc').value})">Unlock</button></div>
<details><summary id=lkt>Make a lock code</summary><p>4 to 8 numbers. You also need the access code you sign in to this page with.</p><input type=password inputmode=numeric id=lkn placeholder="New lock code" autocomplete=off size=14><input type=password id=lka placeholder="This page's access code" autocomplete=off size=22><button onclick="lock('code',{code:$('lkn').value,access:$('lka').value})">Save lock code</button></details><div class=o id=lkm></div></div></section>
<section id=s-test><h2>Test</h2><p class=sub>Try out the game features without waiting for a game.</p><div class=card><h3>Test game</h3><p>About 7 and a half minutes: countdown, TV intro, live plays, goals, intermission and the win screen, with sound and lights.</p><button class="p" onclick="cmd('test')">Start the test game</button><button class="stop" onclick="cmd('stop')">Stop</button></div><div class=card><h3>Win screen</h3><p>The horn blasts, then the win video and song. It is loud.</p><button class="p" onclick="cmd('win')">Play the win screen</button><button class="stop" onclick="cmd('stop')">Stop</button></div><div class=card><h3>What you missed</h3><p>After Shabbos the jumbotron offers every Islanders goal from the games on Shabbos, with the score hidden. This tries it with their last game.</p><button class=p onclick="cmd('missed')">Try it with the last game</button><button class=stop onclick="cmd('stop')">Stop</button></div><div class=card><h3>First snow</h3><p>Shows for half a minute, with the icy white lights.</p><button class=p onclick="cmd('wx_first')">Try the first snow</button></div><div class=card><h3>Another team's real game</h3><p>Follow any team playing tonight, to test live tracking. Type its 3 letters, like TOR. The screen shows a red TEST tag until you switch back.</p><input type=text id=tm placeholder="TOR" maxlength=3 size=5><button class=p onclick="team($('tm').value)">Follow this team</button><button onclick="team('NYI')">Back to the Islanders</button><div class=o id=tmo></div></div><p class=hint>To try only the lights, go to <a href="#lights/effects">Lights</a>. To try only a sound, go to <a href="#sound">Sound</a>.</p></section>
<section id=s-tour><h2>The Showroom</h2><p class=sub>Everything the jumbotron can do, one tap at a time.</p><div class=card><h3>When you're done</h3><p>Puts back what was on before.</p><button class=p onclick="cmd('normal')">Back to normal</button></div>
<div class=card><h3>Hockey night</h3><p>The practice game runs 7 and a half minutes, with sound and lights. The win screen is loud.</p><div class=chips><button onclick="cmd('test')">A whole game</button><button onclick="cmd('win')">Islanders win</button><button onclick="cmd('missed')">Every goal from the last game</button><button onclick="cmd('stop')">Stop</button></div></div>
<div class=card><h3>Weather screens</h3><p>The real weather at your house. The snow tracker and the storm warning use a sample when there is nothing real to show.</p><div class=chips><button onclick="cmd('wv_now')">Temperature</button><button onclick="cmd('wv_wear')">What to wear</button><button onclick="cmd('wv_hours')">Next 8 hours</button><button onclick="cmd('wv_week')">7 days</button><button onclick="cmd('wv_more')">Sun and wind</button><button onclick="cmd('wv_air')">Air quality</button><button onclick="cmd('wv_snow')">Snow tracker</button><button onclick="cmd('wv_shab')">Shabbos weather</button><button onclick="cmd('wv_alert')">Storm warning</button></div></div>
<div class=card><h3>Maps and weather geek</h3><p>All real, right now. The first time, a map takes up to half a minute to load.</p><div class=chips><button onclick="cmd('wv_tmap')">Temperature map</button><button onclick="cmd('wv_radar')">Radar, whole country</button><button onclick="cmd('wv_near')">Radar near you</button><button onclick="cmd('wv_hurr')">Hurricane tracker</button><button onclick="cmd('wv_wind')">Wind map</button><button onclick="cmd('wv_spots')">Hottest and coldest</button><button onclick="cmd('wv_battle')">Forecast battle</button><button onclick="cmd('wv_report')">Report card</button><button onclick="cmd('wv_history')">This day in history</button><button onclick="cmd('wv_fuel')">Storm fuel</button><button onclick="cmd('wv_press')">Air pressure</button><button onclick="cmd('wv_geek')">All the geek screens</button></div></div>
<div class=card><h3>Every kind of sky</h3><p>Pretend numbers, 20 seconds each.</p><div class=chips><button onclick="cmd('wx_s2')">Early morning</button><button onclick="cmd('wx_s5')">Midday</button><button onclick="cmd('wx_s9')">Late afternoon</button><button onclick="cmd('wx_p5')">Partly cloudy</button><button onclick="cmd('wx_cloudy')">Cloudy</button><button onclick="cmd('wx_w5')">Windy</button><button onclick="cmd('wx_drizzle')">Light rain</button><button onclick="cmd('wx_rain')">Rain</button><button onclick="cmd('wx_storm')">Storm</button><button onclick="cmd('wx_snowday')">Snow day</button><button onclick="cmd('wx_snow')">Snow evening</button><button onclick="cmd('wx_fog')">Fog</button><button onclick="cmd('wx_h5')">Haze</button><button onclick="cmd('wx_s10')">Sunset</button><button onclick="cmd('wx_s11')">Dusk</button><button onclick="cmd('wx_night')">Clear night</button><button onclick="cmd('wx_pnight')">Cloudy night</button><button onclick="cmd('wx_nrain')">Rainy night</button><button onclick="cmd('wx_first')">First snow, with lights</button></div></div>
<div class=card><h3>Countdown</h3><p>A sample. Make your own under <a href="#count">Countdowns</a>.</p><div class=chips><button onclick="cmd('cd_sample')">Sample countdown</button></div></div>
<div class=card><h3>A flight you follow comes over your house</h3><p>A pretend flight. It takes about 3 minutes, so you can go outside and practice.</p><div class=chips><button onclick="cmd('flyover')">Sample flyover</button></div></div>
<div class=card><h3>Out the window</h3><p>The planes over the house, and the Kosel live.</p><div class=chips><button onclick="cmd('planes')">Planes</button><button onclick="cmd('planeside')">Planes, side view</button><button onclick="cmd('kosel')">The Kosel</button></div></div>
<div class=card><h3>Light shows</h3><p>Only the lights, a few seconds each.</p><div class=chips><button onclick="lt('horn')">Goal</button><button onclick="lt('win')">Win</button><button onclick="lt('fight')">Fight</button><button onclick="lt('count')">Countdown</button><button onclick="lt('runway')">Runway</button><button onclick="lt('orbit')">Space station</button><button onclick="lt('skyday')">A day at the Kosel</button><button onclick="lt('snow')">First snow</button></div></div></section>
<section id=s-lights><h2>Lights</h2><div class=o id=lm>Checking…</div><div class=tabs><button data-t=every onclick="go('lights/every')">Settings</button><button data-t=effects onclick="go('lights/effects')">See the effects</button><button data-t=setup onclick="go('lights/setup')">Setup</button></div><div data-p=every><div class=card><h3>Settings</h3><p>Each button shows its choice on the strip for 20 seconds and saves it. Orange marks what is in use now.</p><div class=row><div class=lab><b>Lights</b></div><div class=seg><button data-k="on" onclick="lt('on')">On</button><button data-k="off" onclick="lt('off')">Off</button></div></div><div class=row><div class=lab><b>Orange</b><span>1 is lightest, 5 is deepest</span></div><div class=seg><button data-k="orange1" onclick="lt('orange1')">1</button><button data-k="orange2" onclick="lt('orange2')">2</button><button data-k="orange3" onclick="lt('orange3')">3</button><button data-k="orange4" onclick="lt('orange4')">4</button><button data-k="orange5" onclick="lt('orange5')">5</button></div></div><div class=row><div class=lab><b>Blue</b><span>1 is lightest, 5 is deepest</span></div><div class=seg><button data-k="blue1" onclick="lt('blue1')">1</button><button data-k="blue2" onclick="lt('blue2')">2</button><button data-k="blue3" onclick="lt('blue3')">3</button><button data-k="blue4" onclick="lt('blue4')">4</button><button data-k="blue5" onclick="lt('blue5')">5</button></div></div><div class=row><div class=lab><b>Quiet glow</b><span>When nothing is happening</span></div><div class=seg><button data-k="glow1" onclick="lt('glow1')">Soft</button><button data-k="glow2" onclick="lt('glow2')">Medium</button><button data-k="glow3" onclick="lt('glow3')">Bright</button></div></div><div class=row><div class=lab><b>Behind the planes</b></div><div class=seg><button data-k="planes1" onclick="lt('planes1')">Warm white</button><button data-k="planes2" onclick="lt('planes2')">Moonlight</button><button data-k="planes3" onclick="lt('planes3')">Night-sky blue</button><button data-k="planes4" onclick="lt('planes4')">None</button></div></div><div class=row><div class=lab><b>Music timing</b><span>Now: <i id=la1>?</i>. If the lights hit before the music, make them later.</span></div><div class=acts><button onclick="lt('sooner')">A bit sooner</button><button onclick="lt('later')">A bit later</button></div></div><button class="" onclick="lt('t_both')">See both colors together</button><button class="stop" onclick="lt('stop')">Stop showing</button></div></div><div data-p=effects><div class=card><h3>During a game</h3><p>Plays for a few seconds, without sound.</p><button class="" onclick="lt('horn')">Goal</button><button class="" onclick="lt('win')">Win</button><button class="" onclick="lt('opp')">Other team scores</button><button class="" onclick="lt('pp')">Power play</button><button class="" onclick="lt('en')">Empty net</button><button class="" onclick="lt('last')">Last minute</button><button class="" onclick="lt('pen')">Penalty</button><button class="" onclick="lt('fight')">Fight</button><button class="" onclick="lt('count')">Period countdown</button><button class="" onclick="lt('end')">Period ends</button></div><div class=card><h3>Planes and the Kosel</h3><button class="" onclick="lt('alert')">Plane alert</button><button class="" onclick="lt('runway')">Landing</button><button class="" onclick="lt('orbit')">Space station</button><button class="" onclick="lt('skyday')">A day at the Kosel</button></div><button class="stop" onclick="lt('stop')">Stop</button></div><div data-p=setup><p class=hint>You only need this after changing the strip or the wires.</p><div class=card><h3>1. Set up the Pi for the lights</h3><p>One time only. Then restart the Pi, under Updates.</p><button class="p" onclick="lt('setup')">Set up the lights</button></div><div class=card><h3>2. Do they all work?</h3><p>Every light goes red, green, blue, white.</p><button class="p" onclick="lt('t_colors')">Color test</button></div><div class=card><h3>3. Find the last light</h3><p>The first light is green. The red one must be the very last light on the strip.</p><button class="p" onclick="lt('t_ends')">Show first and last</button><button class="" onclick="lt('more')">Red is too early: move it 1 later</button><button class="" onclick="lt('fewer')">No red light: move it 1 back</button><p>Lights on the strip: <b id=ln>?</b></p></div><div class=card><h3>4. Check the two rows</h3><p>Row by the screen is orange. Back row is blue. Inside the hole is dark.</p><button class="p" onclick="lt('t_rows')">Show the rows</button><button class="" onclick="lt('t_chase')">Run around the box</button></div><button class="stop" onclick="lt('stop')">Stop the test</button><p class=hint>Lights dark? Go to <a href="#diag">Diagnostics</a>.</p></div></section>
<section id=s-sound><h2>Sound</h2><p class=sub>Hear any sound on the jumbotron, or change it for your own MP3.</p><div class=o id=su></div><div class=card><div class=snd><div class=lab><b>Goal horn</b><span>Built in</span></div><div class=acts><button onclick="cmd('snd_horn')">Play on the jumbotron</button></div></div><div class=snd><div class=lab><b>Other team scores</b><span>Built in</span></div><div class=acts><button onclick="cmd('snd_opp')">Play on the jumbotron</button></div></div><div class=snd><div class=lab><b>Win song</b><span>Built in</span></div><div class=acts><button onclick="cmd('snd_song')">Play on the jumbotron</button></div></div><div class=snd><div class=lab><b>Pregame hype music</b><span id=h_hype>Checking…</span></div><div class=acts><button onclick="cmd('snd_hype')">Play on the jumbotron</button><label class=pick>Change it<input type=file id=s_hype accept=".mp3,audio/mpeg" onchange="picked('hype')"></label><button class=p id=b_hype style="display:none" onclick="sup('hype')">Save</button></div></div><div class=snd><div class=lab><b>Period ends, or a loss</b><span id=h_period_end>Checking…</span></div><div class=acts><button onclick="cmd('snd_period')">Play on the jumbotron</button><label class=pick>Change it<input type=file id=s_period_end accept=".mp3,audio/mpeg" onchange="picked('period_end')"></label><button class=p id=b_period_end style="display:none" onclick="sup('period_end')">Save</button></div></div><div class=snd><div class=lab><b>Islanders penalty</b><span id=h_penalty>Checking…</span></div><div class=acts><button onclick="cmd('snd_penalty')">Play on the jumbotron</button><label class=pick>Change it<input type=file id=s_penalty accept=".mp3,audio/mpeg" onchange="picked('penalty')"></label><button class=p id=b_penalty style="display:none" onclick="sup('penalty')">Save</button></div></div><div class=snd><div class=lab><b>Other team's penalty</b><span id=h_penalty_opp>Checking…</span></div><div class=acts><button onclick="cmd('snd_penalty_opp')">Play on the jumbotron</button><label class=pick>Change it<input type=file id=s_penalty_opp accept=".mp3,audio/mpeg" onchange="picked('penalty_opp')"></label><button class=p id=b_penalty_opp style="display:none" onclick="sup('penalty_opp')">Save</button></div></div><div class=snd><div class=lab><b>Fight</b><span id=h_fight>Checking…</span></div><div class=acts><button onclick="cmd('snd_fight')">Play on the jumbotron</button><label class=pick>Change it<input type=file id=s_fight accept=".mp3,audio/mpeg" onchange="picked('fight')"></label><button class=p id=b_fight style="display:none" onclick="sup('fight')">Save</button></div></div></div><p class=hint>Your sounds are saved on the Pi only, and updates don't touch them. Saving one restarts the screen, which takes about 15 seconds. The hype music needs its big drop at 2:08. If you hear nothing, run the internet check in <a href="#diag">Diagnostics</a>: it also lists sound problems.</p></section>
<section id=s-sched><h2>Schedule</h2><p class=sub>Pick a day, a time and what to show. The jumbotron does it by itself, every week.</p><div id=scl></div><button class=p onclick="scAdd()">Add a time</button><p class=hint>When you pick more than one thing, they take turns. When the time is up, the screen goes back to what it was doing. An Islanders game always comes first.</p></section>
<section id=s-count><h2>Countdowns</h2><p class=sub>Count down to anything. An Islanders game always comes first.</p><div class=card id=cdf></div><div id=cdl></div></section>
<section id=s-shabbos><h2>Shabbos</h2><p class=sub>The Kosel opens by itself at candle lighting and closes when Shabbos ends.</p><div class=card><div class=o id=sh>Checking…</div><div class=row><div class=lab><b>Shabbos ends at</b></div><div class=seg><button id=sh72 onclick="shab('72')">72 minutes</button><button id=shst onclick="shab('stars')">3 stars</button></div></div><div class=row><div class=lab><b>Open the Kosel by itself</b></div><div class=seg><button id=shon onclick="shab('on')">On</button><button id=shoff onclick="shab('off')">Off</button></div></div></div><p class=hint>An Islanders game still takes over 1 hour before it starts.</p></section>
<section id=s-planes><h2>Planes</h2><p class=sub>Follow a flight, and the extras on the plane screen.</p><div class=card id=ff></div><div id=fls></div><div class=card><h3>Private photo for a plane on the watch list</h3><p>Shown on the card when that plane flies. It stays on this Pi only: never on GitHub, never in updates.</p><input type=text id=preg placeholder="Tail number, like N12345" size=24><input type=file id=pimg accept="image/*"><button class=p onclick="pup()">Save photo</button><div class=o id=pp></div></div><div class=card><h3>Keys</h3><p>You set these once.</p><details><summary>FlightAware key</summary><p>For a plane's last flights. Lookups stop at 900 a month, so they stay inside FlightAware's free amount.</p><input type=text class=key id=fak placeholder="Paste the key" size=30><button onclick="fkey()">Save key</button><button onclick="fkey(true)">Remove key</button><div class=o id=fk></div></details><details><summary>Esri map key</summary><p>Makes the plane map sharp everywhere, including the ocean.</p><input type=text class=key id=esk placeholder="Paste the key" size=30><button onclick="ekey()">Save key</button><button onclick="ekey(true)">Remove key</button><div class=o id=ek></div></details></div></section>
<section id=s-weather><h2>Weather</h2><p class=sub>The weather at your house, and anywhere else you add.</p><div class=card><h3>Weather screen</h3><p>On the jumbotron, swipe left or right to go through the screens. Tap once to go somewhere else.</p><button class=p onclick="cmd('weather')">Show the weather now</button><button onclick="cmd('wv_geek')">Weather geek</button><button onclick="cmd('planes')">Go to planes</button><button onclick="cmd('kosel')">Go to the Kosel</button></div>
<div class=card><h3>Take turns</h3><p>Pick what should take turns, 10 minutes each. It starts only when you press the button or change the list, and it stops when you pick one thing to stay on.</p><div class=chips id=wi></div><button class=p onclick="cmd('turns')">Start taking turns</button></div>
<div class=card><h3>Places</h3><p>The jumbotron only goes through the screens for Home. For another place, tap the little button in the top right corner of the weather screen. It goes back home by itself after 5 minutes.</p><div id=wpl></div><div style="margin-top:14px"><input type=text id=wq style="text-transform:none" placeholder="City, like Jerusalem" size=22 onkeydown="if(event.key==='Enter')wfind()"><button onclick="wfind()">Search</button></div><div id=wr class=chips></div></div>
<div class=card><h3>Screens in the rotation</h3><div class=chips id=ws></div></div>
</section>
<section id=s-diag><h2>Diagnostics</h2><p class=sub>Something not working? Run the check that fits. If you ask Claude for help, copy what it says.</p><div class=card><h3>Scores, sounds or anything missing</h3><p>Tests the Pi's connection to the NHL, the plane data and GitHub, and lists the problems it wrote down.</p><button class=p onclick="get('/admin/net','nc')">Run the internet check</button><div class=o id=nc></div></div><div class=card><h3>Weather maps</h3><p>Asks every weather map service for a real answer. It can take up to a minute.</p><button class=p onclick="get('/admin/maps','mc')">Check the weather maps</button><div class=o id=mc></div></div><div class=card><h3>Goal video or 3D replay</h3><button class=p onclick="chk()">Run the check</button><button onclick="cmd('check')">Play it on the jumbotron</button><div class=o id=k></div></div><div class=card><h3>Touch, or a choppy video</h3><p>How the screen reports your fingers, and how smoothly the last goal video played.</p><button class=p onclick="get('/admin/touch','tc')">Check the screen</button><div class=o id=tc></div></div><div class=card><h3>Lights are dark or wrong</h3><button class=p onclick="post('/lights/check','lb')">Light check</button><button onclick="post('/lights/blink','lb')">Blink the IO18 light</button><div class=o id=lb></div></div><div class=card><h3>Smooth video test</h3><p>It plays three weather films, changes the picture size to fit your screen, and plays them again. It takes about a minute and a half. Stand by the jumbotron: halfway through it asks you to tap a button.</p><button class=p onclick="wx()">Start the test</button><button onclick="get('/admin/weather','wx')">Show the last result</button><button onclick="post('/screen/undo','wx')">Go back to the old picture size</button><div class=o id=wx></div></div><div class=card><h3>Still stuck?</h3><p>The screen goes dark for about a minute.</p><button onclick="rst('p2')">Restart the Pi</button><div class=o id=p2></div></div></section>
<section id=s-update><h2>Updates</h2><p class=sub>The version on the Pi, and the Pi itself.</p><div class=card><h3>Version <span id=ver>__V__</span></h3><p>It checks by itself every 5 minutes, but never during a game. One click here checks now.</p><button class=p onclick="getnew()">Get the newest version</button><div class=o id=gn></div></div><div class=card><h3>Install a zip file</h3><p>For a file Claude gave you. Pick it, then click Install.</p><input type=file id=zip accept=".zip"><button onclick="upd()">Install</button><div class=o id=u></div></div><div class=card><h3>Restart the Pi</h3><p>The screen goes dark for about a minute.</p><button onclick="rst('p')">Restart</button><div class=o id=p></div></div><div class=card><h3>Remote access</h3><p>See and control the Pi's screen from any computer, with Raspberry Pi Connect.</p><button onclick="post('/admin/connect','ra')">Set it up</button><button onclick="get('/admin/status','ra')">Check status</button><div class=o id=ra></div></div><div class=card><h3>This page</h3><p>Bookmark: <b>__ADDR__</b></p><a class=btn href="/auth/logout">Sign out of this device</a></div></section></main>
<script>
const $=i=>document.getElementById(i),show=(i,t)=>{$(i).innerHTML=t};
// one section at a time. The address remembers which one, so a reload or the Back button lands in the same place
function go(h){location.hash=h;}
function open_(){let [a,b]=location.hash.slice(1).split('/');if(!a)try{[a,b]=(localStorage.getItem('jt.sec')||'').split('/');}catch(e){}if(!a||!$('s-'+a)){a='screen';b='';}
 for(const s of document.querySelectorAll('section'))s.classList.toggle('on',s.id==='s-'+a);for(const n of document.querySelectorAll('nav button'))n.setAttribute('aria-current',n.dataset.s===a);
 const q=$('s-'+a),ps=[...q.querySelectorAll('[data-p]')];if(ps.length){if(!ps.some(e=>e.dataset.p===b))b=ps[0].dataset.p;for(const e of ps)e.classList.toggle('on',e.dataset.p===b);for(const e of q.querySelectorAll('[data-t]'))e.classList.toggle('on',e.dataset.t===b);}
 try{localStorage.setItem('jt.sec',a+(ps.length?'/'+b:''));}catch(e){}window.scrollTo(0,0);}
addEventListener('hashchange',open_);open_();
// every click gets a clear answer, in a bar that stays in view at the bottom of the page
function bar(t,c){let b=$('ltbar');if(!b){b=document.createElement('div');b.id='ltbar';b.setAttribute('role','status');b.style.cssText='position:fixed;left:0;right:0;bottom:0;padding:14px 18px;font:700 18px Arial,Helvetica,sans-serif;color:#fff;text-align:center;z-index:9';document.body.appendChild(b);}
 b.style.background=c||'#1b7a38';b.textContent=t;b.style.display='block';clearTimeout(b.t);b.t=setTimeout(()=>b.style.display='none',9000);}
const RED='#a32020';
function rst(i){if(confirm('Restart the jumbotron now? The screen goes dark for about a minute.'))post('/admin/reboot',i);}
function picked(k){const f=$('s_'+k).files[0],b=$('b_'+k);b.style.display=f?'':'none';if(f)b.textContent='Save '+(f.name.length>26?f.name.slice(0,24)+'…':f.name);}

async function team(t){t=(t||'').trim().toUpperCase();if(!/^[A-Z]{3}$/.test(t)){show('tmo','Type 3 letters, like TOR.');return;}
 show('tmo','Sending '+t+' to the jumbotron…');try{const r=await fetch('/cmd/team_'+t,{method:'POST'});if(!r.ok){show('tmo','The jumbotron did not accept it. Is it on version 7.1 or newer?');return;}}catch(e){show('tmo','No answer from the jumbotron.');return;}
 const t0=Date.now()/1000;for(let i=0;i<15;i++){await new Promise(z=>setTimeout(z,2000));try{const j=await (await fetch('/info',{cache:'no-store'})).json();
  if(j.team===t&&j.team_at>t0){show('tmo',t==='NYI'?'✔ Confirmed: the jumbotron is following the Islanders again.':'✔ Confirmed: the jumbotron is now following '+t+'. It shows a red TEST · FOLLOWING '+t+' tag.');return;}}catch(e){}
  show('tmo','Waiting for the jumbotron to switch… '+(30-2*i-2)+' s');}
 show('tmo','The jumbotron has not confirmed after 30 seconds. Restart the Pi (Updates, on the side), then try again.');}
let HP=null;async function sndList(){let j;try{const r=await fetch('/hub/sounds',{cache:'no-store'});if(!r.ok)throw 0;j=await r.json();}catch(e){for(const k of ['hype','period_end','penalty','penalty_opp','fight'])$('h_'+k).textContent='No answer from the jumbotron.';return;}
 for(const k in j){const d=$('h_'+k),i=j[k];if(!d)continue;d.textContent='';if(!i){d.textContent='✖ Nothing saved here yet.';d.style.color='#ffb0a0';continue;}d.style.color='#8fe0a8';
  const t=document.createElement('span');t.textContent='✔ Saved on the Pi'+(i.name?': '+i.name:'')+' ('+i.when+')';d.appendChild(t);const b=document.createElement('button');b.className='b2';b.textContent='▶ Hear it on this device';b.style.cssText='font-size:15px;padding:7px 12px;margin-left:10px';
  b.onclick=()=>{if(HP){HP.pause();const me=HP._b===b;HP._b.textContent='▶ Hear it on this device';HP=null;if(me)return;}const a=new Audio('/sounds/'+k+'.mp3?'+i.at);a._b=b;HP=a;b.textContent='■ Stop';a.onended=()=>{if(HP===a){b.textContent='▶ Hear it on this device';HP=null;}};a.play().catch(()=>{b.textContent='This file does not play';HP=null;});};d.appendChild(b);
  const m=new Audio();m.preload='metadata';m.onloadedmetadata=()=>{if(isFinite(m.duration)){const q=Math.round(m.duration);t.textContent+=', '+(q>59?Math.floor(q/60)+' min '+q%60+' sec':q+' sec')+' long';}};m.src='/sounds/'+k+'.mp3?'+i.at;}}sndList();
async function sup(k){const f=document.getElementById('s_'+k).files[0];if(!f){show('su','Pick the MP3 file first.');return;}show('su','Sending '+f.name+'…');try{const r=await fetch('/hub/sound?slot='+k+'&name='+encodeURIComponent(f.name),{method:'POST',body:f});if(r.ok){$('s_'+k).value='';picked(k);show('su','Saved '+f.name+'. Restarting the screen…');sndList();fetch('/cmd/reload',{method:'POST'}).catch(()=>{});}else show('su','Did not work: '+await r.text())}catch(e){show('su','No answer from the jumbotron.')}}
let LTT=0;function ltShow(j){$('lm').textContent=(j.msg||'')+(j.on===false?' The lights are switched OFF.':'');$('ln').textContent=j.total||'?';const now={on:j.on===true,off:j.on===false};for(const q of ['orange','blue','glow','planes'])now[q+j[q]]=true;for(const e of document.querySelectorAll('[data-k]')){e.classList.toggle('on',!!now[e.dataset.k]);e.setAttribute('aria-pressed',!!now[e.dataset.k]);}$('la1').textContent=(j.late||0)/1000+' seconds';clearTimeout(LTT);if(j.busy)LTT=setTimeout(ltGet,2000);}
async function ltGet(){try{ltShow(await (await fetch('/admin/lights',{cache:'no-store'})).json());}catch(e){$('lm').textContent='No answer from the jumbotron.';}}ltGet();
async function lt(c){try{const r=await fetch('/lights/'+c,{method:'POST'});if(!r.ok)throw 0;const j=await r.json();ltShow(j);ltSaid(c,j);}catch(e){$('lm').textContent='No answer from the jumbotron.';ltSaid(c,null);}}
const LTN={t_colors:'Color test',t_ends:'Show first and last',t_rows:'Show the rows',t_chase:'Run around the box',horn:'Goal',win:'Win',opp:'Other team scores',pp:'Power play',en:'Empty net',last:'Last minute',pen:'Penalty',fight:'Fight',snow:'First snow',count:'Period countdown',end:'Period ends',skyday:'A whole day at the Kosel in 24 seconds',planes1:'Warm white behind the planes (saved)',planes2:'Moonlight behind the planes (saved)',planes3:'Night-sky blue behind the planes (saved)',planes4:'No light behind the planes (saved)',alert:'Plane alert',runway:'Landing',orbit:'Space station',later:'Lights a bit later (saved)',sooner:'Lights a bit sooner (saved)',stop:'Stop the test',on:'Lights on',off:'Lights off',more:'Moved the red light 1 later',fewer:'Moved the red light 1 back',setup:'Set up the lights',orange1:'Orange 1 (saved)',orange2:'Orange 2 (saved)',orange3:'Orange 3 (saved)',orange4:'Orange 4 (saved)',orange5:'Orange 5 (saved)',blue1:'Blue 1 (saved)',blue2:'Blue 2 (saved)',blue3:'Blue 3 (saved)',blue4:'Blue 4 (saved)',blue5:'Blue 5 (saved)',t_both:'See both together',glow1:'Soft glow (saved)',glow2:'Medium glow (saved)',glow3:'Bright glow (saved)'};
function ltSaid(c,j){const off=j&&j.on===false&&!/^t_/.test(j.fx||'')&&c!=='off';
 bar(!j?'✖ The jumbotron did not answer. Nothing was sent.':'✔ The Pi got it at '+new Date().toLocaleTimeString()+': '+(LTN[c]||c)+(off?'. But the lights are switched OFF. Turn them on in Lights.':''),!j?RED:off?'#8a5a00':'');}
async function lock(k,b){try{const r=await fetch('/lock'+(k?'/'+k:''),k?{method:'POST',body:JSON.stringify(b||{})}:{cache:'no-store'});if(!r.ok)throw 0;const j=await r.json();
 $('lk').textContent=!j.set?'No lock code yet. Make one below, or tap Lock on the jumbotron.':j.on?'🔒 The screen is LOCKED.':'The screen is not locked.';$('lk1').style.display=j.set&&!j.on?'':'none';$('lk2').style.display=j.on?'':'none';$('lkt').textContent=j.set?'Change the lock code':'Make a lock code';
 if(k){$('lkm').textContent=j.err||j.ok||'';if(!j.err)for(const i of ['lkc','lkn','lka'])$(i).value='';}}catch(e){$('lk').textContent='No answer from the jumbotron.';}}setTimeout(lock,0);
function shShow(j){const t=x=>new Date(x*1000).toLocaleTimeString('en-US',{timeZone:'America/New_York',hour:'numeric',minute:'2-digit'}),d=new Date(j.s*1000).toLocaleDateString('en-US',{timeZone:'America/New_York',weekday:'long',month:'long',day:'numeric'});
 $('sh').textContent=d+'\\nCandle lighting: '+t(j.s)+'\\nShabbos ends: '+t(j.stars)+' (3 stars) or '+t(j.r72)+' (72 minutes)\\nUsing now: '+t(j.e)+(j.on?'':'\\nThe Kosel will NOT open by itself.');
 for(const [i,on] of [['sh72',j.end==='72'],['shst',j.end!=='72'],['shon',j.on],['shoff',!j.on]]){$(i).classList.toggle('on',on);$(i).setAttribute('aria-pressed',on);}}
let SCHL=[];const SCN=[['scores',"Last night's NHL scores"],['next','Next Islanders game'],['standings','Standings'],['planes','Planes'],['kosel','The Kosel'],['weather','Weather'],['wear','What to wear'],['friday','Shabbos weather, Fridays only: pops up every 10 minutes until candle lighting']],SCD=['Sun','Mon','Tue','Wed','Thu','Fri','Shabbos','Yom Tov'];
function scDraw(){$('scl').innerHTML=SCHL.length?SCHL.map((s,i)=>`<div class=card><div class=row style="border:0;padding-top:0"><div class=lab><b>${s.days.length?s.days.map(d=>SCD[d]).join(', '):'No day picked'}</b></div><div class=seg><button class="${s.on?'on':''}" onclick="scSet(${i},'on',true)">On</button><button class="${s.on?'':'on'}" onclick="scSet(${i},'on',false)">Off</button></div></div><div class=cap>Days</div><div class=chips>${SCD.map((d,j)=>`<button class="${s.days.includes(j)?'on':''}" onclick="scTog(${i},'days',${j})">${d}</button>`).join('')}</div><div class=cap>From and until</div><input type=time value="${s.from}" aria-label="From" onchange="scSet(${i},'from',this.value)"><input type=time value="${s.to}" aria-label="Until" onchange="scSet(${i},'to',this.value)"><div class=cap>Show</div><div class=chips>${SCN.map(([q,n,soon])=>`<button class="${s.show.includes(q)?'on':''}" onclick="scTog(${i},'show','${q}')">${n}${soon?' (when ready)':''}</button>`).join('')}</div><div class=o style="color:#ffc0a0">${scBad(s)}</div><button class=stop onclick="scDel(${i})">Delete this time</button></div>`).join(''):'<div class=card>Nothing is scheduled.</div>';}
const scBad=s=>!s.days.length?'Pick at least one day.':!s.from||!s.to?'Pick both times.':s.to<=s.from?'The second time has to be later than the first.':!s.show.length?'Pick at least one thing to show.':'';
async function scSave(){scDraw();if(SCHL.some(scBad))return;try{const r=await fetch('/schedule/set',{method:'POST',body:JSON.stringify({slots:SCHL})});if(!r.ok)throw 0;SCHL=(await r.json()).slots;scDraw();bar('✔ Saved.');}catch(e){bar('✖ No answer from the jumbotron. Not saved.',RED);}}
function scSet(i,k,v){SCHL[i][k]=v;scSave();}
function scTog(i,k,v){const a=SCHL[i][k],j=a.indexOf(v);if(j<0)a.push(v);else a.splice(j,1);if(k==='days')a.sort();else a.sort((p,q)=>['weather','wear','scores','next','standings','planes','kosel'].indexOf(p)-['weather','wear','scores','next','standings','planes','kosel'].indexOf(q));scSave();}
function scAdd(){SCHL.push({id:'s'+Date.now(),on:true,days:[],from:'07:30',to:'08:30',show:[]});scDraw();}
function scDel(i){if(confirm('Delete this time?')){SCHL.splice(i,1);scSave();}}
(async()=>{try{SCHL=(await (await fetch('/schedule',{cache:'no-store'})).json()).slots;scDraw();}catch(e){$('scl').textContent='No answer from the jumbotron.';}})();
let WS=null,WHOME=null;const WSH=[['now','Temperature'],['wear','What to wear'],['hours','Next 8 hours'],['week','7 days'],['more','Sun and wind'],['air','Air quality'],['snow','Snow tracker, only when snow is coming'],['tmap','Temperature map'],['radar','Radar']],esc=s=>String(s).replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
function wDraw(){if(!WS)return;$('wi').innerHTML=[['planes','Planes'],['weather','Weather'],['kosel','The Kosel']].map(([k,n])=>`<button class="${WS.idle.includes(k)?'on':''}" onclick="wIdle('${k}')">${n}</button>`).join('');
 $('ws').innerHTML=WSH.map(([k,n])=>`<button class="${WS.shows.includes(k)?'on':''}" onclick="wShow('${k}')">${n}</button>`).join('');$('wpl').innerHTML='<div class=row><div class=lab><b>Home</b><span>'+(WS.home===true||WHOME===true?'Using the home spot you saved on the plane screen.':WS.home===false||WHOME===false?'No home spot is saved yet, so it uses the middle of 11691. To save yours: on the plane screen, tap Settings, then Home spot.':'')+'</span></div></div>'+WS.places.map((p,i)=>`<div class=row><div class=lab><input type=text value="${esc(p.name)}" maxlength=30 size=18 style="text-transform:none" aria-label="Name" onchange="WS.places[${i}].name=this.value;wSave()"></div><button class=stop onclick="WS.places.splice(${i},1);wSave()">Remove</button></div>`).join('');}
async function wSave(){try{const r=await fetch('/weather/set',{method:'POST',body:JSON.stringify(WS)});if(!r.ok)throw 0;WS=await r.json();bar('✔ Saved.');}catch(e){bar('✖ No answer from the jumbotron. Not saved.',RED);}wDraw();}
function wIdle(k){const a=WS.idle,j=a.indexOf(k);if(j>=0){if(a.length<2){bar('At least one has to stay on. Pick another one first.',RED);return;}a.splice(j,1);}else a.push(k);wSave();}
function wShow(k){const a=WS.shows,j=a.indexOf(k);if(j>=0){if(a.length<2){bar('At least one screen has to stay on.',RED);return;}a.splice(j,1);}else a.push(k);wSave();}
let WF=[];async function wfind(){const q=$('wq').value.trim();if(q.length<2)return;$('wr').textContent='Searching…';try{const j=await (await fetch('/weather/find?q='+encodeURIComponent(q))).json();WF=j.list||[];$('wr').innerHTML=WF.length?WF.map((p,i)=>`<button onclick="wadd(${i})">${esc(p.name)}${p.where?', '+esc(p.where):''}</button>`).join(''):(j.why?esc(j.why):'Nothing found with that name.');}catch(e){$('wr').textContent='No answer from the jumbotron.';}}
function wadd(i){if(WS.places.length>=12){bar('12 places is the most it keeps.',RED);return;}const p=WF[i];WS.places.push({name:p.name,lat:p.lat,lon:p.lon});$('wr').innerHTML='';$('wq').value='';wSave();}
(async()=>{try{WS=await (await fetch('/weather/set',{cache:'no-store'})).json();WHOME=WS.home;wDraw();}catch(e){}})();
async function shab(k){try{const r=await fetch('/shabbos'+(k?'/'+k:''),k?{method:'POST'}:{cache:'no-store'});if(!r.ok)throw 0;shShow(await r.json());}catch(e){$('sh').textContent='No answer from the jumbotron.';}}shab();
// countdowns
const cdE=t=>String(t).replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';'),CDU=['months','days','hours','minutes','seconds'],CDC=[['blue','Blue','#1040b8'],['navy','Navy','#0d1b3e'],['purple','Purple','#4a1fa8'],['green','Green','#0b6b45'],['teal','Teal','#0a6478'],['red','Red','#a81424'],['orange','Orange','#c8500a'],['black','Black','#101114']],CDW=[['turns','Takes turns'],['all','All the time'],['hand','Only when I press Show']],cdCap=t=>t[0].toUpperCase()+t.slice(1);
const cdNew=()=>({id:'',name:'',date:'',time:'',units:['days','hours','minutes','seconds'],color:'blue',when:'hand',lights:true});let CDL=null,CDF=cdNew();
function cdKeep(){for(const k of['name','date','time']){const e=$('cd_'+k);if(e)CDF[k]=e.value;}}
function cdSet(k,v){cdKeep();CDF[k]=v;cdForm();cdAuto();}
const CDP=[['days','hours','minutes','seconds'],['hours','minutes','seconds'],['minutes','seconds'],['seconds'],['days','hours'],['days'],['hours'],['months','days'],['months','days','hours','minutes','seconds']];
// the numbers it will show for this day, counted from now
function cdSay(U,d,t){const ny=new Date(new Date().toLocaleString('en-US',{timeZone:'America/New_York'})),day=!U.some(u=>/hours|minutes|seconds/.test(u));let a=day?new Date(ny.getFullYear(),ny.getMonth(),ny.getDate()):ny,z=d?new Date(d+'T'+(!day&&t||'00:00')):new Date(+a+7*864e5+(day?0:5*36e5+12*6e4));if(z<a)return '';const o=[];
 if(U.includes('months')){const add=k=>{const q=new Date(a);q.setDate(1);q.setMonth(q.getMonth()+k);q.setDate(Math.min(a.getDate(),new Date(q.getFullYear(),q.getMonth()+1,0).getDate()));return q;};let n=0;while(add(n+1)<=z)n++;o.push([n,'months']);a=add(n);}
 let r=Math.round((z-a)/1000);for(const [u,k] of [['days',86400],['hours',3600],['minutes',60],['seconds',1]])if(U.includes(u)){const n=u==='days'&&day?Math.round(r/k):Math.floor(r/k);o.push([n,u]);r-=n*k;}
 while(o.length>1&&!o[0][0])o.shift();return o.map(([n,u])=>n.toLocaleString('en-US')+' '+(n===1?u.slice(0,-1):u)).join(' · ');}
function cdPickU(i){cdKeep();CDF.units=[...cdOpts()[i]];cdForm();cdAuto();}
// a countdown that is already on the list saves every change by itself
function cdBad(c){const at=new Date(c.date+'T'+(c.time||'23:59'));return !c.name?'Type what it is for.':!c.date?'Pick the day.':at<new Date()?'That day is already over. Pick a later one.':!CDL?'No answer from the jumbotron. Reload this page.':'';}
let cdQ=Promise.resolve('');
function cdAuto(){if(!CDF.id)return cdQ;cdKeep();const c={...CDF,name:CDF.name.trim()},bad=cdBad(c);if(bad){show('cdo',bad);cdQ=Promise.resolve(bad);return cdQ;}show('cdo','');cdQ=cdQ.then(()=>cdPut(CDL.map(q=>q.id===c.id?c:q))).then(m=>{m?bar('✖ '+m,RED):bar('✔ Saved.');return m;});return cdQ;}
async function cdShow(i){if(CDF.id===i&&await cdAuto())return;cmd('cd_'+i);}
function cdOpts(){const k=CDF.units.join();return CDP.some(u=>u.join()===k)?CDP:[CDF.units,...CDP];}
function cdForm(){const c=CDF,seg=(k,L)=>L.map(([v,n])=>`<button class="${c[k]===v?'on':''}" onclick="cdSet('${k}',${typeof v==='string'?`'${v}'`:v})">${n}</button>`).join('');
 $('cdf').innerHTML=`<h3>${c.id?'Change '+cdE((CDL.find(q=>q.id===c.id)||c).name):'New countdown'}</h3><div class=cdn><div class=cap>What is it for?</div><input type=text id=cd_name maxlength=24 size=24 placeholder="Opening Day" value="${cdE(c.name)}" onchange="cdAuto()"></div><div class=cap>What day, and what time?</div><input type=date id=cd_date value="${cdE(c.date)}" aria-label="Day" onchange="cdKeep();cdForm();cdAuto()"><input type=time id=cd_time value="${cdE(c.time)}" aria-label="Time" onchange="cdKeep();cdForm();cdAuto()"><p>Leave the time empty if only the day matters.</p><div class=cap>How should it count? Pick one.</div><div class=cdu>${cdOpts().map((u,i)=>`<button class="${u.join()===c.units.join()?'on':''}" onclick="cdPickU(${i})"><b>${cdSay(u,c.date,c.time)||u.map(cdCap).join(', ')}</b><span>${u.length===1?'Only '+u[0]:u.map(cdCap).join(', ')}</span></button>`).join('')}</div><div class=cap>Color</div><div class="chips sw">${CDC.map(([k,n,h])=>`<button class="${c.color===k?'on':''}" onclick="cdSet('color','${k}')"><i style="background:${h}"></i>${n}</button>`).join('')}</div><div class=cap>When to show it</div><div class=chips>${seg('when',CDW)}</div><p>${{turns:'Only when the jumbotron is set to Take turns: 1 minute out of every 10.',all:'It stays on until you pick something else. Hockey still comes first.',hand:'It never comes up by itself.'}[c.when]}</p>${c.time?`<div class=cap>Lights when it gets to zero</div><div class=chips>${seg('lights',[[true,'On'],[false,'Off']])}</div>`:''}${c.id?`<p>Every change is saved by itself.</p><button class=p onclick="cdShow('${c.id}')">Show now</button><button onclick="cdAuto().then(m=>m||cdStop())">Done</button>`:'<button class=p onclick="cdSave(1)">Save and show now</button><button onclick="cdSave()">Only save</button>'}<div class=o id=cdo style="color:#ffc0a0"></div>`;}
function cdStop(){CDF=cdNew();cdForm();}
function cdList(){const now=new Date().toLocaleDateString('en-CA',{timeZone:'America/New_York'});$('cdl').innerHTML=CDL.length?'<div class=card><h3>Your countdowns</h3>'+CDL.map(c=>{const d=new Date(c.date+'T12:00:00'),dt=d.toLocaleDateString('en-US',{weekday:'long',month:'long',day:'numeric',year:'numeric'}),tm=c.time?', '+new Date('2020-01-01T'+c.time).toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit'}):'',old=c.date<now;return `<div class=row><div class=lab><b>${cdE(c.name)}</b><span>${dt}${tm}</span><span>Counts in ${c.units.length>1?c.units.slice(0,-1).join(', ')+' and '+c.units[c.units.length-1]:c.units[0]}</span><span>${old?'Finished. It does not show anymore.':CDW.find(w=>w[0]===c.when)[1]}</span></div><div>${old?'':`<button class=p onclick="cdShow('${c.id}')">Show now</button>`}<button onclick="cdEdit('${c.id}')">Change</button><button class=stop onclick="cdDel('${c.id}')">Delete</button></div></div>`;}).join('')+`<p class=hint style="margin-top:12px">After Show now, this puts the screen back the way it was. <button onclick="cmd('normal')">Back to normal</button></p></div>`:'';}
async function cdPut(L){let r;try{r=await fetch('/countdowns/set',{method:'POST',body:JSON.stringify({list:L})});}catch(e){return 'No answer from the jumbotron. Not saved.';}if(!r.ok)return (await r.text())||'Not saved.';CDL=(await r.json()).list;cdList();return '';}
async function cdSave(go){cdKeep();const c={...CDF,name:CDF.name.trim()};let m=!c.name?'Type what it is for.':!c.date?'Pick the day.':!c.units.length?'Pick what to count in.':'';const at=new Date(c.date+'T'+(c.time||'23:59'));if(!m&&at<new Date())m='That day is already over. Pick a later one.';if(!m&&!CDL)m='No answer from the jumbotron. Reload this page.';if(m){show('cdo',m);return;}
 const was=c.id;if(!was)c.id='c'+Date.now().toString(36);m=await cdPut(was?CDL.map(q=>q.id===was?c:q):[...CDL,c]);if(m){show('cdo',cdE(m));return;}CDF=cdNew();cdForm();if(go)cmd('cd_'+c.id);else bar('✔ Saved. The jumbotron has it within a few seconds.');}
function cdEdit(i){CDF={...CDL.find(c=>c.id===i)};cdForm();window.scrollTo(0,0);}
async function cdDel(i){const c=CDL.find(q=>q.id===i);if(!c||!confirm('Delete the countdown '+c.name+'?'))return;const m=await cdPut(CDL.filter(q=>q.id!==i));if(CDF.id===i)cdStop();m?bar('✖ '+m,RED):bar('✔ Deleted.');}
cdForm();(async()=>{try{CDL=(await (await fetch('/countdowns',{cache:'no-store'})).json()).list;cdList();}catch(e){$('cdl').textContent='No answer from the jumbotron.';}})();
async function cmd(c){bar('Sending…','#1d5cab');try{const r=await fetch('/cmd/'+c,{method:'POST'});r.ok?bar('✔ Sent. The jumbotron does it within 3 seconds.'):bar('✖ The jumbotron did not accept it.',RED);}catch(e){bar('✖ No answer from the jumbotron. Nothing was sent.',RED);}}
// the page reloads itself as soon as the jumbotron has restarted into a new version, so the new buttons always show
const PV='__BOOT__';async function verWatch(){try{const j=await (await fetch('/info',{cache:'no-store'})).json();$('st').textContent='Version '+j.version+' · Connected';$('st').style.color='#8fe0a8';if(j.version&&(j.boot||'')!==PV){const r=await fetch('/',{cache:'no-store'});if(r.ok){location.reload();return;}}}catch(e){$('st').textContent='No answer from the jumbotron';$('st').style.color='#ffb0a0';}setTimeout(verWatch,4000);}verWatch();
async function wx(){show('wx','Starting on the jumbotron…');try{const a=(await (await fetch('/admin/weather',{cache:'no-store'})).json()).at,r=await fetch('/cmd/wxtest',{method:'POST'});if(!r.ok)throw 0;for(let i=0;i<130;i++){await new Promise(z=>setTimeout(z,2000));let j;try{j=await (await fetch('/admin/weather',{cache:'no-store'})).json();}catch(e){continue;}if(j.at!==a){$('wx').textContent=j.msg;return;}show('wx','Running. Watch the jumbotron. '+(i*2+2)+' seconds so far.');}show('wx','It did not finish. Click Stop under Screen, then tell Claude.');}catch(e){show('wx','No answer from the jumbotron.');}}
async function getnew(){show('gn','Checking GitHub… this can take up to a minute.');try{const j=await (await fetch('/admin/getnew',{method:'POST'})).json();show('gn',j.msg);}catch(e){show('gn','No answer from the jumbotron. Wait a minute and try again.');}}
async function upd(){const f=$('zip').files[0];if(!f){show('u','Pick the zip file first.');return}show('u','Uploading…');const fd=new FormData();fd.append('zip',f);
 try{const r=await fetch('/update',{method:'POST',body:fd});show('u',r.ok?'Installed. This page reloads by itself in a few seconds.':'That did not work: '+(await r.text()).replace(/<[^>]+>/g,' '));}catch(e){show('u','No answer from the jumbotron.')}}
async function chk(){show('k','Checking… about 10 seconds');try{const j=await (await fetch('/check/run')).json();show('k',(j.steps||[]).map(s=>(s.ok?'✅ ':'❌ ')+s.txt).join('\\n')+(j.ppt?'\\n\\n<a href="/check/replay">Download the 3D replay data</a>':''))}catch(e){show('k','No answer.')}}
// follow a flight: now or later, with a name
let FF={id:'',q:'',name:'',later:false,day:'',time:''},FL=null;
function ffKeep(){for(const [k,i] of [['q','fl'],['name','fn'],['day','fd'],['time','ft']]){const e=$(i);if(e)FF[k]=e.value;}}
function ffForm(){$('ff').innerHTML=`<h3>${FF.id?'Change the flight':'Follow a flight'}</h3><div class=cap>Flight number</div><input type=text id=fl placeholder="B6 123" size=10 value="${cdE(FF.q)}"><div class=cdn><div class=cap>Who is on it?</div><input type=text id=fn maxlength=20 size=20 placeholder="You can leave this empty" value="${cdE(FF.name)}"></div>${FF.id?'':`<div class=cap>When</div><div class=chips><button class="${FF.later?'':'on'}" onclick="ffWhen(false)">Now</button><button class="${FF.later?'on':''}" onclick="ffWhen(true)">Later</button></div>`}${FF.later?`<div class=cap>What day does it take off, and what time?</div><input type=date id=fd value="${cdE(FF.day)}" aria-label="Day"><input type=time id=ft value="${cdE(FF.time)}" aria-label="Time"><p>Use New York time, even if it takes off somewhere else. The jumbotron looks for the plane from 1 hour before, and goes to it when it takes off.</p>`:''}<button class=p onclick="fol()">${FF.id?'Save':FF.later?'Set it up':'Follow this flight'}</button>${FF.id?'<button class=stop onclick="ffNew()">Cancel</button>':''}<div class=o id=f style="color:#ffc0a0"></div>`;}
function ffWhen(v){ffKeep();FF.later=v;ffForm();}
function ffNew(){FF={id:'',q:'',name:'',later:false,day:'',time:''};ffForm();}
const ffPost=(p,o)=>fetch(p,{method:'POST',headers:{'Accept':'application/json','Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams(o).toString()});
async function fol(){ffKeep();if(!FF.q.trim()){show('f','Type the flight number.');return;}if(FF.later&&!(FF.day&&FF.time)){show('f','Pick the day and the takeoff time.');return;}
 const o={q:FF.q,name:FF.name,id:FF.id};if(FF.later){o.day=FF.day;o.time=FF.time;}try{const r=await ffPost('/track/set',o),j=await r.json();if(!r.ok){show('f',cdE(j.error));return;}const l=FF.later;ffNew();ffList(j);bar(l?'✔ Set up. It is on the list below.':'✔ Looking for the plane. It can take 15 seconds.');}catch(e){show('f','No answer from the jumbotron.');}}
const ffT=t=>new Date(t*1000).toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit',timeZone:'America/New_York'});
function ffRow(t,sub,b){return `<div class=row><div class=lab><b>${cdE(t.name?t.name+', '+t.q:t.q)}</b><span>${cdE(sub)}</span></div><div>${b}</div></div>`;}
function ffList(j){FL=j;const A=j.all||[],L=j.later||[],ci=a=>a&&(a.city||a.code)||'';let h='';
 if(A.length)h+='<div class=card><h3>Following now</h3>'+A.map(t=>{const r=t.route||{},w=[r.from&&r.to?ci(r.from)+' to '+ci(r.to):'',{searching:'looking for the plane',gate:'on the ground',air:(t.where||'in the air'),lost:'out of tracker range',landed:'landed'}[t.state]||'',t.state==='air'&&t.eta?'lands '+ffT(t.eta):''].filter(Boolean).join(', ');return ffRow(t,w[0].toUpperCase()+w.slice(1),`<button onclick="ffName('${t.id}')">Name</button><button class=stop onclick="ffDel('${t.id}')">Stop</button>`);}).join('')+'</div>';
 if(L.length)h+='<div class=card><h3>Coming up</h3>'+L.map(t=>ffRow(t,new Date(t.when*1000).toLocaleDateString('en-US',{weekday:'long',month:'long',day:'numeric',timeZone:'America/New_York'})+', '+ffT(t.when)+(t.state==='gate'?', at the gate':t.state==='searching'?', looking for the plane':''),`<button onclick="ffEdit('${t.id}')">Change</button><button class=stop onclick="ffDel('${t.id}')">Delete</button>`)).join('')+'</div>';
 if($('fls').innerHTML!==h)$('fls').innerHTML=h;}
async function ffLoad(){try{ffList(await (await fetch('/track/state?lite=1',{cache:'no-store'})).json());}catch(e){}}
async function ffDel(i){const t=[...FL.all,...FL.later].find(q=>q.id===i);if(!t||!confirm('Stop and remove '+(t.name||t.q)+'?'))return;const r=await ffPost('/track/clear',{id:i});ffList(await r.json());if(FF.id===i)ffNew();}
async function ffName(i){const t=FL.all.find(q=>q.id===i),n=t&&prompt('Who is on '+t.q+'?',t.name||'');if(n==null)return;const r=await ffPost('/track/clear',{id:i,rename:1,name:n});ffList(await r.json());}
function ffEdit(i){const t=FL.later.find(q=>q.id===i),d=new Date(t.when*1000);FF={id:i,q:t.q,name:t.name||'',later:true,day:d.toLocaleDateString('en-CA',{timeZone:'America/New_York'}),time:d.toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit',timeZone:'America/New_York'})};ffForm();window.scrollTo(0,0);}
ffForm();ffLoad();setInterval(()=>{if($('s-planes').classList.contains('on'))ffLoad();},8000);
async function pup(){const f=$('pimg').files[0],r=$('preg').value.trim();if(!f||!r){show('pp','Type the tail number and pick the photo.');return}show('pp','Saving…');
 try{const x=await fetch('/hub/private?reg='+encodeURIComponent(r),{method:'POST',body:f});show('pp',x.ok?'Saved on the Pi as '+r.toUpperCase()+'.':'Did not work: '+await x.text())}catch(e){show('pp','No answer.')}}
async function fkey(rm){show('fk','Saving…');try{const x=await fetch('/hub/key',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key:rm?'':$('fak').value})});const j=await x.json();$('fak').value='';show('fk',j.set?'Key saved. Lookups this month: '+(j.used||0)+' of '+(j.limit_at||900)+'.':'No key saved.')}catch(e){show('fk','No answer.')}}
async function ekey(rm){show('ek','Saving…');try{const x=await fetch('/hub/esrikey',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key:rm?'':$('esk').value})});const j=await x.json();$('esk').value='';show('ek',j.esri?'Key saved. The plane map switches over the next time it opens (or restart the Pi).':'No key saved.')}catch(e){show('ek','No answer.')}}
async function post(u,i){show(i,'Working…');try{const j=await (await fetch(u,{method:'POST'})).json();show(i,(j.msg||'')+(j.url?'\\n\\n<a target=_blank href="'+j.url+'">'+j.url+'</a>':'')+(j.log?'\\n'+j.log.join('\\n'):''))}catch(e){show(i,'Sent. If the Pi is restarting, this page stops answering for a minute.')}}
async function get(u,i){show(i,'Checking…');try{const j=await (await fetch(u)).json();show(i,j.msg)}catch(e){show(i,'No answer.')}}
</script></body></html>"""

class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=HERE, **k)
    def log_message(self, *a): pass
    def send_bytes(self, body, ctype, code=200):
        if isinstance(body, str): body = body.encode()
        self.send_response(code); self.send_header('Content-Type', ctype)
        self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def local_only(self):
        return self.client_address[0] in ('127.0.0.1', '::1')
    def authed(self):
        if self.local_only(): return True
        a = _auth(); c = self.headers.get('Cookie') or ''
        tok = ''
        for part in c.split(';'):
            k, _, v = part.strip().partition('=')
            if k == 'jt': tok = v
        return bool(tok) and any(hmac.compare_digest(tok, t) for t in a.get('tokens', []))
    def hub_login(self, msg=''):
        body = (HUB_LOGIN_BODY if _auth().get('hash') else HUB_SETUP_BODY).replace('__MSG__', msg)
        return self.send_bytes(HUB_LOGIN.replace('__BODY__', body), 'text/html; charset=utf-8')
    def redirect(self, to, cookie=None):
        self.send_response(303); self.send_header('Location', to)
        if cookie is not None: self.send_header('Set-Cookie', cookie)
        self.send_header('Content-Length', '0'); self.end_headers()
    def do_GET(self):
        p = urllib.parse.urlparse(self.path)
        try:
            if not self.local_only():
                if p.path in ('/', '/admin', '/controls'):
                    if not self.authed(): return self.hub_login()
                    return self.send_bytes(HUB_PAGE.replace('__V__', version()).replace('__BOOT__', BOOT).replace('__ADDR__', nice_address() or ('http://' + my_ip() + ':8765')), 'text/html; charset=utf-8')
                if p.path == '/auth/logout':
                    return self.redirect('/', 'jt=; Max-Age=0; Path=/')
                if not self.authed():
                    if p.path in ('/update', '/check', '/track') or self.headers.get('Sec-Fetch-Dest') == 'document' or 'text/html' in (self.headers.get('Accept') or ''): return self.redirect('/')
                    return self.send_bytes('Sign in first: open the control page.', 'text/plain', 401)
            if p.path == '/lock': return self.send_bytes(json.dumps(lock_state()), 'application/json')
            if p.path == '/update':
                return self.send_bytes(UPDATE_PAGE.replace('__V__', version()), 'text/html; charset=utf-8')
            if p.path == '/admin':
                return self.send_bytes(ADMIN_PAGE.replace('__V__', version()), 'text/html; charset=utf-8')
            if p.path == '/admin/net':
                return self.send_bytes(json.dumps({'msg': net_report()}), 'application/json')
            if p.path == '/admin/maps': return self.send_bytes(json.dumps({'msg': maps_check()}), 'application/json')
            if p.path == '/admin/touch':
                return self.send_bytes(json.dumps({'msg': touch_report()}), 'application/json')
            if p.path == '/hub/sounds':
                names, out = sound_names(), {}
                for k in SOUND_SLOTS:
                    f = os.path.join(HERE, 'sounds', k + '.mp3')
                    if os.path.isfile(f) and os.path.getsize(f): m = os.path.getmtime(f); out[k] = {'name': names.get(k, ''), 'at': int(m), 'when': time.strftime('%b %d, %I:%M %p', time.localtime(m)).replace(' 0', ' ')}
                    else: out[k] = None
                return self.send_bytes(json.dumps(out), 'application/json')
            if p.path == '/extras': return self.send_bytes(json.dumps(extras_get()), 'application/json')
            if p.path == '/shabbos': return self.send_bytes(json.dumps(shabbos()), 'application/json')
            if p.path == '/weather/set': return self.send_bytes(json.dumps(dict(wxset_get(), home=WX_MEM.get('home'))), 'application/json')
            if p.path == '/weather/now':
                q = urllib.parse.parse_qs(p.query)
                try: la, lo = float(q['lat'][0]), float(q['lon'][0]); assert -90 <= la <= 90 and -180 <= lo <= 180
                except Exception: return self.send_bytes('no', 'text/plain', 400)
                if self.local_only() and 'home' in q: WX_MEM['home'] = q['home'][0] == '1'
                return self.send_bytes(json.dumps(wx_now(la, lo)), 'application/json')
            if p.path == '/weather/first':
                q = urllib.parse.parse_qs(p.query)
                try: j = wx_first(float(q['lat'][0]), float(q['lon'][0]))
                except Exception as e: j = {'go': False, 'why': str(e)[:120]}
                return self.send_bytes(json.dumps(j), 'application/json')
            if p.path.startswith('/weather/') and p.path[9:] in ('grid', 'storms', 'spots', 'battle', 'report', 'history', 'press', 'aloft', 'radar', 'radar/img'):
                k = p.path[9:]; q = urllib.parse.parse_qs(p.query)
                if not GEEK: return self.send_bytes('{"why":"the map program did not start"}', 'application/json')
                try: la, lo = float((q.get('lat') or ['40.601'])[0]), float((q.get('lon') or ['-73.753'])[0]); assert -90 <= la <= 90 and -180 <= lo <= 180
                except Exception: return self.send_bytes('no', 'text/plain', 400)
                v = 'us' if (q.get('v') or [''])[0] == 'us' else 'near'
                try:
                    if k == 'radar/img': return self.send_bytes(GEEK.radar_img(v, la, lo, float(q['t'][0]), 'noaa' if (q.get('src') or [''])[0] == 'noaa' else 'iem'), 'image/png')
                    j = GEEK.radar(v, la, lo) if k == 'radar' else getattr(GEEK, k)() if k in ('grid', 'storms', 'spots') else getattr(GEEK, k)(la, lo)
                except Exception as e:
                    if k == 'radar/img': return self.send_bytes('no picture', 'text/plain', 502)
                    j = {'why': str(e)[:160], 'at': 0}
                return self.send_bytes(json.dumps(j), 'application/json')
            if p.path == '/weather/find':
                try: j = {'list': wx_find((urllib.parse.parse_qs(p.query).get('q') or [''])[0])}
                except Exception: j = {'why': 'The place search did not answer. Try again in a minute.'}
                return self.send_bytes(json.dumps(j), 'application/json')
            if p.path == '/countdowns': return self.send_bytes(json.dumps(count_get()), 'application/json')
            if p.path == '/schedule': return self.send_bytes(json.dumps(sched_get()), 'application/json')
            if p.path == '/admin/lights':
                return self.send_bytes(json.dumps(lights_state()), 'application/json')
            if p.path == '/admin/weather':
                return self.send_bytes(json.dumps(wx_report()), 'application/json')
            if p.path == '/admin/status':
                c, o = _run(['rpi-connect', 'status'], 15)
                return self.send_bytes(json.dumps({'msg': o or 'no answer'}), 'application/json')
            if p.path == '/check':
                return self.send_bytes(CHECK_PAGE, 'text/html; charset=utf-8')
            if p.path == '/check/replay':
                try:
                    with open(os.path.join(HERE, 'check_replay.json'), 'rb') as f: body = f.read()
                except OSError: return self.send_bytes('Run the check first.', 'text/plain', 404)
                self.send_response(200); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Disposition', 'attachment; filename="replay_data.json"')
                self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body); return
            if p.path == '/check/run':
                return self.send_bytes(json.dumps(check_run()), 'application/json')
            if p.path == '/track':
                return self.send_bytes(TRACK_PAGE, 'text/html; charset=utf-8')
            if p.path == '/track/state':
                if 'near=1' in p.query and self.local_only(): TRACK_NEAR[0] = time.time()
                return self.send_bytes(json.dumps(track_state('lite' in p.query)), 'application/json')
            if p.path == '/info':
                saved = ''
                try: saved = open(REPO_NAME_FILE).read().strip()
                except Exception: pass
                return self.send_bytes(json.dumps({'ip': my_ip(), 'boot': BOOT, 'version': version(), 'team': STATE.get('team', ''), 'team_at': STATE.get('team_at', 0), 'github': saved or 'not found yet', 'address': nice_address() or ('http://' + my_ip() + ':8765'), 'throttled': POWER.latest() if POWER else None}), 'application/json')
            if not self.local_only():  # the rest is only for the jumbotron screen itself
                return self.send_bytes('Not available from other devices.', 'text/plain', 403)
            if p.path == '/cmd':
                return self.send_bytes(json.dumps(dict(CMD, set=SETN['n'])), 'application/json')
            if p.path == '/led':
                lq = urllib.parse.parse_qs(p.query)
                if LEDS and 'night' in lq: LEDS.night(lq['night'][0] == '1')
                elif LEDS and led_late(lq.get('pg', [''])[0], lq.get('n', ['0'])[0]): pass
                elif LEDS: 
                    num = lambda k: float(lq[k][0]) if re.fullmatch(r'-?\d{1,4}(\.\d+)?', lq.get(k, [''])[0]) else None
                    LEDS.set_fx(lq.get('fx', [''])[0], lq.get('c', [''])[0], lq.get('then', [None])[0], num('pos'), num('cd'), lq.get('team', [None])[0])
                return self.send_bytes('ok', 'text/plain')
            if p.path == '/mode':
                mq = urllib.parse.parse_qs(p.query)
                STATE['mode'] = mq.get('m', ['?'])[0]; STATE['mode_at'] = time.time()
                if STATE['mode'] in ('live', 'int'): STATE['game_at'] = time.time()
                if mq.get('team'): STATE['team'] = ''.join(c for c in mq['team'][0] if c.isalpha())[:3].upper(); STATE['team_at'] = time.time()
                return self.send_bytes('ok', 'text/plain')
            if p.path.startswith('/nhl/'):
                rest = p.path[5:] + (('?' + p.query) if p.query else '')
                try:
                    body, ct = fetch(NHL + rest, 3, deadline=10); NETSTATE['nhl_ok'] = time.time(); return self.send_bytes(body, ct)
                except Exception as e:
                    why = net_reason(e); problem('NHL ' + rest.split('/')[0] + ': ' + why)
                    return self.send_bytes(why, 'text/plain', 502)
            if p.path == '/earthcam': return self.send_bytes(json.dumps(earthcam()), 'application/json')
            if p.path == '/beat': NETSTATE['beat'] = time.time(); return self.send_bytes('ok', 'text/plain')
            if p.path == '/ping':
                b = NETSTATE.get('beat')
                return self.send_bytes('ok %d' % (time.time() - b) if b else 'ok -', 'text/plain')
            if p.path == '/problem':
                problem('screen: ' + urllib.parse.parse_qs(p.query).get('m', [''])[0][:300]); return self.send_bytes('ok', 'text/plain')
            if p.path == '/img':
                u = urllib.parse.parse_qs(p.query).get('u', [''])[0]
                if urllib.parse.urlparse(u).hostname not in IMG_HOSTS: return self.send_bytes(b'no', 'text/plain', 403)
                body, ct = fetch(u, 86400); return self.send_bytes(body, ct)
            if p.path.startswith('/air/'):
                q = urllib.parse.parse_qs(p.query)
                try:
                    if p.path == '/air/near': return self.send_bytes(air_near(q), 'application/json')
                    if p.path == '/air/iss_tle': return self.send_bytes(iss_tle(), 'text/plain')
                    if p.path == '/air/cool': return self.send_bytes(air_cool(), 'application/json')
                    if p.path == '/air/path': return self.send_bytes(air_path(q), 'application/json')
                    if p.path == '/air/info': return self.send_bytes(air_info(q), 'application/json')
                    if p.path == '/air/photo': body, ct = air_photo(q); return self.send_bytes(body, ct)
                    if p.path == '/air/logo': return self.send_bytes(air_logo(q), 'image/svg+xml')
                    if p.path == '/air/tile':
                        body, ct = air_tile(q)
                        self.send_response(200); self.send_header('Content-Type', ct); self.send_header('Cache-Control', 'max-age=2592000')
                        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body); return
                    if p.path == '/air/geo': return self.send_bytes(air_geo(q), 'application/json')
                    if p.path == '/air/team': return self.send_bytes(air_team(q), 'application/json')
                    if p.path == '/air/hex': return self.send_bytes(air_hex(q), 'application/json')
                    if p.path == '/air/reg': return self.send_bytes(air_reg(q), 'application/json')
                    if p.path == '/air/log': return self.send_bytes(air_log(q), 'application/json')
                    if p.path == '/air/key': return self.send_bytes(air_key_status(), 'application/json')
                    if p.path == '/air/mine': body, ct = air_mine(q); return self.send_bytes(body, ct)
                    if p.path == '/air/eta': return self.send_bytes(json.dumps(fa_eta(q.get('cs', [''])[0], near=True) or {}), 'application/json')
                    if p.path == '/air/esri':
                        body, ct = air_esri(q)
                        self.send_response(200); self.send_header('Content-Type', ct); self.send_header('Cache-Control', 'max-age=86400')
                        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body); return
                except PermissionError:
                    return self.send_bytes(b'no', 'text/plain', 403)
                except FileNotFoundError:
                    return self.send_bytes(b'none', 'text/plain', 404)
                return self.send_bytes(b'no', 'text/plain', 404)
            if p.path == '/clip':
                vid = ''.join(ch for ch in urllib.parse.parse_qs(p.query).get('id', [''])[0] if ch.isdigit())
                info = json.loads(clip_info(vid))
                if urllib.parse.parse_qs(p.query).get('local', [''])[0] == '1':
                    try:
                        clip_local(vid, info['mp4']); info['local'] = '/clipfile?id=' + vid
                    except Exception as e:
                        info['local_err'] = str(e)[:80]
                return self.send_bytes(json.dumps(info), 'application/json')
            if p.path == '/clipfile':
                vid = ''.join(ch for ch in urllib.parse.parse_qs(p.query).get('id', [''])[0] if ch.isdigit())
                path = os.path.join(CLIP_DIR, vid + '.mp4')
                if not vid or not os.path.isfile(path): return self.send_bytes(b'no', 'text/plain', 404)
                return self.send_part(path, 'video/mp4')
            m = re.fullmatch(r'/sounds/([a-z0-9_]+\.mp3)', p.path)        # sounds in pieces, so the page can jump to the middle of a song
            if m and os.path.isfile(os.path.join(HERE, 'sounds', m.group(1))): return self.send_part(os.path.join(HERE, 'sounds', m.group(1)), 'audio/mpeg')
            if p.path == '/vstat':
                q2 = urllib.parse.parse_qs(p.query)
                VSTAT.update({k: ''.join(c for c in q2.get(k, ['0'])[0] if c.isdigit())[:7] for k in ('d', 't', 'w', 'h')}); VSTAT['at'] = time.strftime('%I:%M %p')
                return self.send_bytes(b'ok', 'text/plain')
            if p.path == '/ppt':
                u = urllib.parse.parse_qs(p.query).get('u', [''])[0]
                if urllib.parse.urlparse(u).hostname not in PPT_HOSTS: return self.send_bytes(b'no', 'text/plain', 403)
                body, ct = fetch(u, 3600, referer='https://www.nhl.com/'); return self.send_bytes(body, 'application/json')
        except Exception as e:
            return self.send_bytes(str(e), 'text/plain', 502)
        self._nocache = True  # program files: the browser must always ask for the newest copy (so an update shows without a restart)
        return super().do_GET()
    def send_part(self, path, kind):
        size = os.path.getsize(path); start, end = 0, size - 1; rng = self.headers.get('Range') or ''
        if not re.fullmatch(r'bytes=(\d+-\d*|-\d+)', rng) or not size: rng = ''
        if rng.startswith('bytes='):
            a, _, b = rng[6:].split(',')[0].partition('-')
            if a.strip(): start = int(a); end = int(b) if b.strip() else size - 1
            elif b.strip(): start = max(0, size - int(b))
            end = min(end, size - 1)
            if start > end: return self.send_bytes(b'', 'text/plain', 416)
            self.send_response(206); self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, size))
        else:
            self.send_response(200)
        if kind == 'audio/mpeg': self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Type', kind); self.send_header('Accept-Ranges', 'bytes'); self.send_header('Content-Length', str(end - start + 1)); self.end_headers()
        with open(path, 'rb') as f:
            f.seek(start); left = end - start + 1
            while left > 0:
                b = f.read(min(262144, left))
                if not b: break
                self.wfile.write(b); left -= len(b)
        return
    def end_headers(self):
        if getattr(self, '_nocache', False) and self.path.split('?')[0].rsplit('.', 1)[-1].lower() in ('html', 'js', 'css', 'json', 'txt', '') :
            self.send_header('Cache-Control', 'no-cache')
        super().end_headers()
    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        if path == '/weather/first/done' and self.local_only(): snow_mark(); return self.send_bytes('ok', 'text/plain')
        if path in ('/screen/try', '/screen/keep', '/screen/back') and self.local_only():
            try: j = screen_try() if path.endswith('try') else {'ok': screen_keep()} if path.endswith('keep') else (screen_back(), {'ok': True})[1]
            except Exception as e: j = {'ok': False, 'msg': str(e)}
            return self.send_bytes(json.dumps(j), 'application/json')
        if path == '/screen/undo':
            try: m = screen_undo()
            except Exception as e: m = 'That did not work: %s' % e
            return self.send_bytes(json.dumps({'msg': m}), 'application/json')
        if path == '/weather/speed' and self.local_only():   # the weather speed test, sent by the jumbotron screen when it is done
            try:
                n = int(self.headers.get('Content-Length') or 0); r = json.loads(self.rfile.read(min(n, 20000)) or b'{}'); r['at'] = time.time()
                with open(WX_FILE, 'w') as f: json.dump(r, f)
            except Exception as e: return self.send_bytes(str(e), 'text/plain', 400)
            return self.send_bytes('ok', 'text/plain')
        if path == '/air/key' and self.local_only():  # the logbook key, typed on the Pi itself
            try:
                n = int(self.headers.get('Content-Length') or 0)
                key = json.loads(self.rfile.read(min(n, 4096)) or b'{}').get('key', '')
                key = ''.join(c for c in str(key) if c.isalnum() or c in '-_')[:128]
                k = _keys()
                if key: k['aeroapi'] = key
                else: k.pop('aeroapi', None)
                _save_keys(k)
                with LOCK:
                    for ck in [c for c in CACHE if str(c).startswith('log:')]: CACHE.pop(ck, None)
                return self.send_bytes(air_key_status(), 'application/json')
            except Exception as e:
                return self.send_bytes(str(e), 'text/plain', 400)
        if path in ('/auth/set', '/auth/login'):
            n = int(self.headers.get('Content-Length') or 0); form = urllib.parse.parse_qs(self.rfile.read(min(n, 2000)).decode('utf-8', 'replace'))
            code = form.get('code', [''])[0]; a = _auth()
            if path == '/auth/set':
                if a.get('hash'): return self.hub_login('A code is already set. Sign in with it.')
                if len(code) < 4: return self.hub_login('Use at least 4 characters.')
                if code != form.get('code2', [''])[0]: return self.hub_login('The two codes are different. Try again.')
                salt = secrets.token_hex(16); a = {'salt': salt, 'hash': _hash(code, salt), 'tokens': []}
            else:
                if time.time() < LOGIN_FAILS['until']: return self.hub_login('Too many wrong tries. Wait a minute.')
                if not a.get('hash') or not hmac.compare_digest(_hash(code, a['salt']), a['hash']):
                    LOGIN_FAILS['n'] += 1
                    if LOGIN_FAILS['n'] >= 5: LOGIN_FAILS['n'] = 0; LOGIN_FAILS['until'] = time.time() + 60
                    return self.hub_login('Wrong code.')
                LOGIN_FAILS['n'] = 0
            tok = secrets.token_hex(24); a.setdefault('tokens', []).append(tok); a['tokens'] = a['tokens'][-20:]; _save_auth(a)
            return self.redirect('/', 'jt=%s; Max-Age=31536000; Path=/; HttpOnly; SameSite=Strict' % tok)
        if path == '/auth/reset' and self.local_only():
            if _lock().get('hash'):
                try: code = str(json.loads(self.rfile.read(min(int(self.headers.get('Content-Length') or 0), 2000)) or b'{}').get('code') or '')
                except Exception: code = ''
                e = lock_try(code)
                if e: return self.send_bytes(json.dumps({'err': e}), 'application/json')
            _save_auth({}); return self.send_bytes(json.dumps({'ok': True}), 'application/json')
        if not self.authed():
            return self.send_bytes('Sign in first: open the control page.', 'text/plain', 401)
        if path in ('/track/set', '/track/clear'):
            n = int(self.headers.get('Content-Length') or 0); form = urllib.parse.parse_qs(self.rfile.read(min(n, 2000)).decode('utf-8', 'replace'))
            q = form.get('q', [''])[0] or urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get('q', [''])[0]
            try:
                g = lambda k: form.get(k, [''])[0]
                if path == '/track/set': track_set(q, g('name'), g('day'), g('time'), g('id'), g('hex'))
                elif g('name') or g('rename'): track_name(g('id'), g('name'))
                else: track_clear(g('id'))
                if 'json' in (self.headers.get('Accept') or ''): return self.send_bytes(json.dumps(track_state()), 'application/json')
                self.send_response(303); self.send_header('Location', '/track'); self.send_header('Content-Length', '0'); self.end_headers(); return
            except ValueError as e:
                if 'json' in (self.headers.get('Accept') or ''): return self.send_bytes(json.dumps({'error': str(e)}), 'application/json', 400)
                return self.send_bytes('<html><body style="font-family:Arial;padding:30px;font-size:22px">%s<p><a href="/track">Back</a></p></body></html>' % e, 'text/html; charset=utf-8', 400)
        if path == '/admin/reboot':
            # the jumbotron runs in the signed-in desktop, which may restart the Pi without a password; sudo -n is the backup
            tried = []
            for cmd in (['systemctl', 'reboot'], ['sudo', '-n', 'reboot'], ['sudo', '-n', 'systemctl', 'reboot']):
                c, o = _run(cmd, 15); tried.append('%s: %s' % (' '.join(cmd), o or ('ok' if c == 0 else 'failed')))
                if c == 0:
                    return self.send_bytes(json.dumps({'msg': 'Restarting. The jumbotron comes back in about a minute.'}), 'application/json')
            return self.send_bytes(json.dumps({'msg': 'The Pi did not allow the restart.', 'log': tried}), 'application/json')
        if path.startswith('/lights/') and LEDS:
            c = path[8:]
            if c == 'setup':
                if not LIGHTS['busy']:
                    LIGHTS.update(busy=True, ok=None, log='Starting'); threading.Thread(target=lights_setup, daemon=True).start()
            elif c in ('t_colors', 't_ends', 't_rows', 't_chase', 't_both'): LEDS.set_fx(c)
            elif c in ('horn', 'win', 'opp', 'pp', 'en', 'last', 'pen', 'fight', 'count', 'alert', 'runway', 'orbit', 'end', 'skyday', 'snow'): LEDS.demo(c)
            elif re.fullmatch(r'planes[1-4]', c): LEDS.planes(int(c[-1]))
            elif c in ('later', 'sooner'): LEDS.late(50 if c == 'later' else -50)
            elif c in ('more', 'fewer'): LEDS.total(1 if c == 'more' else -1); LEDS.set_fx('t_ends')
            elif c == 'stop': LEDS.stop_test()
            elif c in ('on', 'off'): LEDS.switch(c == 'on')
            elif re.fullmatch(r'orange[1-5]', c): LEDS.orange(int(c[-1]))
            elif re.fullmatch(r'glow[1-3]', c): LEDS.glow(int(c[-1]))
            elif re.fullmatch(r'blue[1-5]', c): LEDS.blue(int(c[-1]))
            elif c == 'check': return self.send_bytes(json.dumps({'msg': lights_check()}), 'application/json')
            elif c == 'blink': return self.send_bytes(json.dumps({'msg': lights_blink()}), 'application/json')
            else: return self.send_bytes('no', 'text/plain', 404)
            return self.send_bytes(json.dumps(lights_state()), 'application/json')
        if path == '/admin/getnew':
            done, msg = github_update()
            self.send_bytes(json.dumps({'msg': msg, 'ok': done}), 'application/json')
            if done: threading.Thread(target=lambda: (time.sleep(1.5), restart_helper()), daemon=True).start()
            return
        if path == '/admin/connect':
            return self.send_bytes(json.dumps(admin_connect()), 'application/json')
        if path == '/hub/key':
            try:
                n = int(self.headers.get('Content-Length') or 0)
                key = json.loads(self.rfile.read(min(n, 4096)) or b'{}').get('key', '')
                key = ''.join(c for c in str(key) if c.isalnum() or c in '-_')[:128]
                k = _keys()
                if key: k['aeroapi'] = key
                else: k.pop('aeroapi', None)
                _save_keys(k)
                with LOCK:
                    for ck in [c for c in CACHE if str(c).startswith('log:')]: CACHE.pop(ck, None)
                return self.send_bytes(air_key_status(), 'application/json')
            except Exception as e:
                return self.send_bytes(str(e), 'text/plain', 400)
        if path == '/hub/esrikey':
            try:
                n = int(self.headers.get('Content-Length') or 0)
                key = json.loads(self.rfile.read(min(n, 8192)) or b'{}').get('key', '')
                key = ''.join(c for c in str(key) if c.isalnum() or c in '-_.')[:600]
                k = _keys()
                if key: k['esri'] = key
                else: k.pop('esri', None)
                _save_keys(k)
                return self.send_bytes(air_key_status(), 'application/json')
            except Exception as e:
                return self.send_bytes(str(e), 'text/plain', 400)
        if path == '/hub/private':
            reg = ''.join(c for c in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get('reg', [''])[0].upper() if c.isalnum() or c == '-')[:10]
            n = int(self.headers.get('Content-Length') or 0)
            if not reg or n <= 0 or n > 15 * 1024 * 1024: return self.send_bytes('Pick a photo under 15 MB and type the tail number.', 'text/plain', 400)
            data = self.rfile.read(n)
            ext = '.png' if data[:8] == b'\x89PNG\r\n\x1a\n' else '.webp' if data[8:12] == b'WEBP' else '.jpg' if data[:3] == b'\xff\xd8\xff' else ''
            if not ext: return self.send_bytes('That is not a JPG, PNG or WEBP photo.', 'text/plain', 400)
            os.makedirs(PRIVATE_DIR, exist_ok=True)
            for name in os.listdir(PRIVATE_DIR):
                if os.path.splitext(name)[0].upper() == reg: os.remove(os.path.join(PRIVATE_DIR, name))
            with open(os.path.join(PRIVATE_DIR, reg + ext), 'wb') as f: f.write(data)
            return self.send_bytes('ok', 'text/plain')
        if path == '/hub/sound':
            # AK's own sound files (hype music, period-end buzzer, anthems): saved on the Pi only, never in GitHub or the zips
            slot = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get('slot', [''])[0]
            if slot not in ('hype', 'period_end', 'penalty', 'penalty_opp', 'fight', 'anthem_us', 'anthem_ca'): return self.send_bytes('Unknown sound.', 'text/plain', 400)
            n = int(self.headers.get('Content-Length') or 0)
            if n <= 0 or n > 25 * 1024 * 1024: return self.send_bytes('Pick an MP3 under 25 MB.', 'text/plain', 400)
            data = self.rfile.read(n)
            if not (data[:3] == b'ID3' or (data[0] == 0xFF and (data[1] & 0xE0) == 0xE0)): return self.send_bytes('That is not an MP3 file.', 'text/plain', 400)
            os.makedirs(os.path.join(HERE, 'sounds'), exist_ok=True)
            with open(os.path.join(HERE, 'sounds', slot + '.mp3'), 'wb') as f: f.write(data)
            names = sound_names(); names[slot] = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get('name', [''])[0][:80]
            with open(os.path.join(HERE, 'sounds', 'names.json'), 'w') as f: json.dump(names, f)
            keep_sounds()
            return self.send_bytes('ok', 'text/plain')
        if path in ('/lock/on', '/lock/off', '/lock/code', '/lock/new', '/lock/check'):
            try: f = json.loads(self.rfile.read(min(int(self.headers.get('Content-Length') or 0), 2000)) or b'{}')
            except Exception: f = {}
            return self.send_bytes(json.dumps(lock_do(path[6:], f if isinstance(f, dict) else {})), 'application/json')
        if path == '/weather/set':
            try: n = int(self.headers.get('Content-Length') or 0); d = wxset_clean(json.loads(self.rfile.read(min(n, 20000)) or b'{}')); wxset_save(d); SETN['n'] = time.time()
            except Exception as e: return self.send_bytes(str(e), 'text/plain', 400)
            return self.send_bytes(json.dumps(d), 'application/json')
        if path == '/countdowns/set':
            try: n = int(self.headers.get('Content-Length') or 0); d = count_clean(json.loads(self.rfile.read(min(n, 40000)) or b'{}')); count_save(d); SETN['n'] = time.time()
            except OSError: return self.send_bytes('The Pi could not save it.', 'text/plain', 500)
            except Exception as e: return self.send_bytes(str(e), 'text/plain', 400)
            return self.send_bytes(json.dumps(d), 'application/json')
        if path == '/schedule/set':
            try: n = int(self.headers.get('Content-Length') or 0); d = sched_clean(json.loads(self.rfile.read(min(n, 40000)) or b'{}')); sched_save(d); SETN['n'] = time.time()
            except Exception as e: return self.send_bytes(str(e), 'text/plain', 400)
            return self.send_bytes(json.dumps(d), 'application/json')
        if path.startswith('/shabbos/'):
            k = path[9:]
            if k in ('on', 'off'): shabbos_set(on=k == 'on')
            elif k in ('72', 'stars'): shabbos_set(end=k)
            else: return self.send_error(404)
            SETN['n'] = time.time()
            return self.send_bytes(json.dumps(shabbos()), 'application/json')
        if path.startswith('/cmd/'):
            c = path[5:]
            if c not in ('normal', 'hockey', 'turns', 'flyover', 'planeside', 'missed', 'wx_first', 'check', 'test', 'stop', 'win', 'credits', 'kosel', 'planes', 'weather', 'wxtest', 'night_on', 'night_off', 'snd_horn', 'snd_opp', 'snd_period', 'snd_song', 'snd_hype', 'snd_penalty', 'snd_penalty_opp', 'snd_fight', 'reload') and not re.fullmatch(r'team_[A-Z]{3}|wx_[a-z0-9]{2,8}|wv_[a-z]{3,8}|cd_[a-z0-9]{1,14}', c): return self.send_bytes('no', 'text/plain', 404)
            CMD['id'] += 1; CMD['cmd'] = c
            return self.send_bytes('ok', 'text/plain')
        if path != '/update': return self.send_bytes('no', 'text/plain', 404)
        try:
            install_zip(read_multipart_file(self))
            self.send_bytes('<html><body style="font-family:Arial;background:#021d47;color:#fff;padding:40px">'
                            '<h1>Done!</h1><p style="font-size:22px">The jumbotron is updating itself. In about 15 seconds the new version is on the screen.</p></body></html>',
                            'text/html; charset=utf-8')
            threading.Timer(1.5, restart_helper).start()
        except Exception as e:
            self.send_bytes('<html><body style="font-family:Arial;padding:40px"><h1>That did not work</h1><p style="font-size:20px">%s</p>'
                            '<p><a href="/update">Try again</a></p></body></html>' % e, 'text/html; charset=utf-8', 400)


# ---------- automatic updates from GitHub (checked every hour, never during a game) ----------
# The jumbotron's GitHub folder is found by its number, so a new GitHub username doesn't break updates.
REPO_ID = '1501117726'
REPO_NAME_FILE = os.path.join(HERE, 'repo_name.txt')
def repo_name():
    try:
        req = urllib.request.Request('https://api.github.com/repositories/' + REPO_ID, headers={'User-Agent': 'KannerKreationsJumbotron', 'Accept': 'application/vnd.github+json'})
        with urllib.request.urlopen(req, timeout=15) as r: name = json.loads(r.read()).get('full_name') or ''
        if '/' in name:
            try: open(REPO_NAME_FILE, 'w').write(name)
            except Exception: pass
            return name
    except Exception:
        pass
    try: return open(REPO_NAME_FILE).read().strip()
    except Exception: return ''
STATE = {'mode': 'boot', 'mode_at': 0}
UPD = {'lock': threading.Lock(), 'last': ''}
def restart_helper():
    # becomes the new version in place, so it does not depend on launch.sh being there to start it again
    try: sys.stdout.flush(); os.execv(sys.executable, [sys.executable, os.path.join(HERE, 'jumbotron_server.py')])
    except Exception: os._exit(0)
def game_on():
    # also true for 15 minutes after the final horn, so an update never cuts off the win video and song
    if STATE['mode'] in ('live', 'int', 'pre'): return time.time() - STATE['mode_at'] < 120
    return time.time() - STATE.get('game_at', 0) < 900
_ledn = {'pg': '', 'n': 0}; _ledl = threading.Lock()
def led_late(pg, n):
    """True when a newer light order from the same screen already came in."""
    if not pg or not n.isdigit(): return False
    with _ledl:
        if pg == _ledn['pg'] and int(n) <= _ledn['n']: return True
        _ledn['pg'] = pg; _ledn['n'] = int(n); return False
def github_update():
    """Installs whatever version is on GitHub if it differs from ours. Returns (installed, words for the control page)."""
    if game_on(): return False, 'A game is on or just ended, so nothing was installed. It will update by itself about 15 minutes after the game.'
    if not UPD['lock'].acquire(blocking=False): return False, 'It is already updating. Give it a minute.'
    try:
        name = repo_name()
        if not name: return False, 'Could not find the GitHub folder. Is the Pi on the Wi-Fi?'
        req = urllib.request.Request('https://raw.githubusercontent.com/%s/main/VERSION.txt?t=%d' % (name, time.time()), headers={'User-Agent': 'Mozilla/5.0', 'Cache-Control': 'no-cache'})
        with urllib.request.urlopen(req, timeout=15) as r: remote = r.read().decode().strip()
        if not remote or remote == version(): return False, '✔ You already have the newest version (%s).' % version()
        req = urllib.request.Request('https://codeload.github.com/%s/zip/refs/heads/main' % name, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=90) as r: data = r.read()
        old = version(); install_zip(data); problem('updated from GitHub: %s to %s' % (old, version()))
        return True, 'Version %s is installed. This page reloads by itself in a few seconds.' % version()
    except Exception as e:
        t = 'the update from GitHub did not work: %s' % e
        if UPD['last'] != t: UPD['last'] = t; problem(t)
        return False, 'That did not work: %s' % e
    finally: UPD['lock'].release()
def auto_update_loop():
    time.sleep(25)
    while True:
        try:
            if github_update()[0]: time.sleep(1); restart_helper()
        except Exception: pass
        time.sleep(300)

def start_watchdog():
    # the watchdog runs on its own, so it can restart this helper if it ever gets stuck
    w = os.path.join(HERE, 'watchdog.py')
    if os.environ.get('JUMBO_NO_WATCHDOG') or not os.path.isfile(w): return
    try:
        import subprocess
        subprocess.Popen([sys.executable, w], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e: problem('could not start the watchdog: %s' % e)

class S(socketserver.ThreadingMixIn, http.server.HTTPServer): daemon_threads = True; allow_reuse_address = True
if __name__ == '__main__':
    if os.environ.get('JUMBO_NO_AUTOUPDATE') != '1': threading.Thread(target=auto_update_loop, daemon=True).start()
    threading.Thread(target=track_loop, daemon=True).start()
    if LEDS: LEDS.start()
    threading.Thread(target=screen_boot, daemon=True).start()
    if os.environ.get('JUMBO_NO_AUTOUPDATE') != '1': start_watchdog()
    if POWER:
        try: POWER.start()
        except Exception as e: problem('power check did not start: %s' % e)
    threading.Thread(target=lambda: (time.sleep(20), repo_name()), daemon=True).start()
    keep_sounds()
    S(('0.0.0.0', 8765), H).serve_forever()
