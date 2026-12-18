#!/usr/bin/env python3
# Kanner Kreations Jumbotron helper (version 3)
#  - shows the screen files to the browser
#  - fetches NHL data, logos, photos and goal-replay data for it
#  - lets you update the jumbotron from any computer on your Wi-Fi: http://<pi address>:8765/update
import http.server, socketserver, urllib.request, urllib.parse, urllib.error, os, time, threading, json, socket, zipfile, io, shutil, tempfile, sys
HERE = os.path.dirname(os.path.abspath(__file__))
NHL = os.environ.get('JUMBO_NHL', 'https://api-web.nhle.com/v1/')
IMG_HOSTS = ('assets.nhle.com',)
PPT_HOSTS = ('wsr.nhle.com',)
CACHE = {}; LOCK = threading.Lock()

def fetch(url, ttl, referer=None):
    now = time.time()
    with LOCK:
        hit = CACHE.get(url)
        if hit and now - hit[0] < ttl: return hit[1], hit[2]
    h = {'User-Agent': 'Mozilla/5.0 (KannerKreationsJumbotron/3)'}
    if referer: h['Referer'] = referer; h['Origin'] = referer.rstrip('/')
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=12) as r:
        body = r.read(); ctype = r.headers.get('Content-Type', 'application/octet-stream')
    with LOCK:
        CACHE[url] = (now, body, ctype)
        if len(CACHE) > 400:
            for k in sorted(CACHE, key=lambda k: CACHE[k][0])[:100]: CACHE.pop(k, None)
    return body, ctype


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
    best = sorted(mp4, key=lambda x: abs((x.get('height') or 720) - 720))[0]
    out = json.dumps({'mp4': best['src'], 'seconds': (j.get('duration') or 0) / 1000.0}).encode()
    with LOCK: CACHE[url] = (time.time(), out, 'application/json')
    return out

# ---------- flight tracker data (shown when there is no game) ----------
# Live planes: adsb.fi open data (personal, non-commercial use; at most 1 request a second; the screen credits adsb.fi).
# Plane and route facts: adsbdb.com. Airline logos: Soaring Symbols on the jsDelivr CDN, saved on the Pi after the first download.
ADSBFI = os.environ.get('JUMBO_ADSBFI', 'https://opendata.adsb.fi/api/')
ADSBDB = os.environ.get('JUMBO_ADSBDB', 'https://api.adsbdb.com/v0/')
LOGO_CDN = os.environ.get('JUMBO_LOGOS', 'https://cdn.jsdelivr.net/npm/soaring-symbols@0.6.5/dist/airlines/')
PHOTO_HOSTS = tuple(os.environ.get('JUMBO_PHOTO_HOSTS', 'airport-data.com').split(','))
LOGO_DIR = os.path.join(HERE, 'tracker_cache', 'logos')
AIR = {'fi_next': 0.0, 'fi_pause': 0.0, 'db_next': 0.0, 'db_pause': 0.0, 'ps_next': 0.0, 'ps_pause': 0.0}
# Plane photos: Planespotters.net public photo API (photographer named on screen, photo links to its page, picture loaded straight from Planespotters by the screen)
PLANESPOTTERS = os.environ.get('JUMBO_PS', 'https://api.planespotters.net/pub/photos/hex/')
PS_AGENT = 'KannerKreationsJumbotron/4 (home flight display; +https://github.com/OWNER/jumbotron)'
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
        with urllib.request.urlopen(req, timeout=12) as r: return r.status, r.read()
    except urllib.error.HTTPError as e:
        if e.code == 429:
            with AIR_LOCK: AIR[kind + '_pause'] = time.time() + 120
        return e.code, e.read() or b''

def air_near(q):
    lat = max(-85.0, min(85.0, float(q.get('lat', ['0'])[0])))
    lon = ((float(q.get('lon', ['0'])[0]) + 180) % 360) - 180
    dist = max(1, min(250, int(float(q.get('dist', ['25'])[0]))))
    url = ADSBFI + 'v3/lat/%.2f/lon/%.2f/dist/%d' % (lat, lon, dist)
    with LOCK:
        hit = CACHE.get(url)
        if hit and time.time() - hit[0] < 4: return hit[1]
    try:
        code, body = _air_get(url, 'fi', 1.1)
    except Exception:
        if hit: return hit[1]
        raise
    if code != 200:
        if hit: return hit[1]
        raise ValueError('adsb.fi answered %s' % code)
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

try:
    sys.path.insert(0, HERE); import leds as LEDS
except Exception:
    LEDS = None

def my_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(('10.255.255.255', 1)); ip = s.getsockname()[0]; s.close(); return ip
    except Exception: return '127.0.0.1'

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
    def do_GET(self):
        p = urllib.parse.urlparse(self.path)
        try:
            if p.path == '/update':
                return self.send_bytes(UPDATE_PAGE.replace('__V__', version()), 'text/html; charset=utf-8')
            if p.path == '/info':
                return self.send_bytes(json.dumps({'ip': my_ip(), 'version': version()}), 'application/json')
            if not self.local_only():  # other computers may only use the update page
                return self.send_bytes('Open /update to update the jumbotron.', 'text/plain', 403)
            if p.path == '/led':
                lq = urllib.parse.parse_qs(p.query)
                if LEDS: LEDS.set_fx(lq.get('fx', [''])[0], lq.get('c', [''])[0])
                return self.send_bytes('ok', 'text/plain')
            if p.path == '/mode':
                STATE['mode'] = urllib.parse.parse_qs(p.query).get('m', ['?'])[0]; STATE['mode_at'] = time.time()
                return self.send_bytes('ok', 'text/plain')
            if p.path.startswith('/nhl/'):
                rest = p.path[5:] + (('?' + p.query) if p.query else '')
                body, ct = fetch(NHL + rest, 3); return self.send_bytes(body, ct)
            if p.path == '/img':
                u = urllib.parse.parse_qs(p.query).get('u', [''])[0]
                if urllib.parse.urlparse(u).hostname not in IMG_HOSTS: return self.send_bytes(b'no', 'text/plain', 403)
                body, ct = fetch(u, 86400); return self.send_bytes(body, ct)
            if p.path.startswith('/air/'):
                q = urllib.parse.parse_qs(p.query)
                try:
                    if p.path == '/air/near': return self.send_bytes(air_near(q), 'application/json')
                    if p.path == '/air/info': return self.send_bytes(air_info(q), 'application/json')
                    if p.path == '/air/photo': body, ct = air_photo(q); return self.send_bytes(body, ct)
                    if p.path == '/air/logo': return self.send_bytes(air_logo(q), 'image/svg+xml')
                except PermissionError:
                    return self.send_bytes(b'no', 'text/plain', 403)
                return self.send_bytes(b'no', 'text/plain', 404)
            if p.path == '/clip':
                vid = ''.join(ch for ch in urllib.parse.parse_qs(p.query).get('id', [''])[0] if ch.isdigit())
                return self.send_bytes(clip_info(vid), 'application/json')
            if p.path == '/ppt':
                u = urllib.parse.parse_qs(p.query).get('u', [''])[0]
                if urllib.parse.urlparse(u).hostname not in PPT_HOSTS: return self.send_bytes(b'no', 'text/plain', 403)
                body, ct = fetch(u, 3600, referer='https://www.nhl.com/'); return self.send_bytes(body, 'application/json')
        except Exception as e:
            return self.send_bytes(str(e), 'text/plain', 502)
        return super().do_GET()
    def do_POST(self):
        if urllib.parse.urlparse(self.path).path != '/update': return self.send_bytes('no', 'text/plain', 404)
        try:
            install_zip(read_multipart_file(self))
            self.send_bytes('<html><body style="font-family:Arial;background:#021d47;color:#fff;padding:40px">'
                            '<h1>Done!</h1><p style="font-size:22px">The jumbotron is updating itself. In about 15 seconds the new version is on the screen.</p></body></html>',
                            'text/html; charset=utf-8')
            threading.Timer(1.5, lambda: os._exit(0)).start()  # launch.sh starts the new helper right away
        except Exception as e:
            self.send_bytes('<html><body style="font-family:Arial;padding:40px"><h1>That did not work</h1><p style="font-size:20px">%s</p>'
                            '<p><a href="/update">Try again</a></p></body></html>' % e, 'text/html; charset=utf-8', 400)


# ---------- automatic updates from GitHub (checked every hour, never during a game) ----------
REPO_RAW = 'https://raw.githubusercontent.com/OWNER/jumbotron/main/'
REPO_ZIP = 'https://codeload.github.com/OWNER/jumbotron/zip/refs/heads/main'
STATE = {'mode': 'boot', 'mode_at': 0}
def auto_update_loop():
    time.sleep(90)
    while True:
        try:
            busy = STATE['mode'] in ('live', 'int', 'pre') and time.time() - STATE['mode_at'] < 120
            if not busy:
                req = urllib.request.Request(REPO_RAW + 'VERSION.txt?t=%d' % time.time(), headers={'User-Agent': 'Mozilla/5.0', 'Cache-Control': 'no-cache'})
                with urllib.request.urlopen(req, timeout=15) as r: remote = r.read().decode().strip()
                if remote and remote != version():
                    req = urllib.request.Request(REPO_ZIP, headers={'User-Agent': 'Mozilla/5.0'})
                    with urllib.request.urlopen(req, timeout=60) as r: data = r.read()
                    install_zip(data)
                    os._exit(0)  # launch.sh restarts the helper; the screen reloads itself
        except Exception:
            pass
        time.sleep(3600)

class S(socketserver.ThreadingMixIn, http.server.HTTPServer): daemon_threads = True; allow_reuse_address = True
if __name__ == '__main__':
    if os.environ.get('JUMBO_NO_AUTOUPDATE') != '1': threading.Thread(target=auto_update_loop, daemon=True).start()
    S(('0.0.0.0', 8765), H).serve_forever()
