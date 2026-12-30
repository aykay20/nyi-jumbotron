# The big weather maps and the weather geek screens: where the numbers come from.
# Nothing is made up. If a service does not answer, the last real answer is used for a while, and then the screen says it has nothing.
#   Temperature, wind, storm fuel, models, history: Open-Meteo.com (CC BY 4.0)     Radar: NWS radars, put together by the Iowa Environmental Mesonet, or NOAA
#   Hurricanes: National Hurricane Center     Thermometers: airport reports from aviationweather.gov and the National Weather Service
import csv, datetime, gzip, io, json, math, os, re, threading, time, urllib.parse, zipfile
E = os.environ.get; HOME = os.path.expanduser('~')
METEO = E('JUMBO_METEO', 'https://api.open-meteo.com/v1/forecast'); PREV = E('JUMBO_PREV', 'https://previous-runs-api.open-meteo.com/v1/forecast'); ARCH = E('JUMBO_ARCH', 'https://archive-api.open-meteo.com/v1/archive')
IEM = E('JUMBO_IEM', 'https://mesonet.agron.iastate.edu/cgi-bin/wms/nexrad/n0q-t.cgi'); NOAA = E('JUMBO_NOAA', 'https://opengeo.ncep.noaa.gov/geoserver/conus/conus_bref_qcd/ows')
NHC = E('JUMBO_NHC', 'https://www.nhc.noaa.gov/CurrentStorms.json'); METAR = E('JUMBO_METAR', 'https://aviationweather.gov/data/cache/metars.cache.csv.gz'); NWS = E('JUMBO_NWSAPI', 'https://api.weather.gov')
UA = {'User-Agent': '(KannerKreationsJumbotron, github.com/aykay20/nyi-jumbotron)'}
get = None; say = lambda s: None          # the server hands these over: one web request with a hard time limit, and the problem log
def setup(g, p):
    global get, say
    get, say = g, p
def ask(url, q, limit=20): return json.loads(get(url + '?' + urllib.parse.urlencode(q, safe=','), UA, limit)[0])
KEEP = {}; LK = {}; GL = threading.Lock()
def kept(key, ttl, stale, make, wait=120, disk=False):
    """the answer to one question, asked again only after ttl seconds. No answer: the last one, for up to stale seconds"""
    path = os.path.join(HOME, '.jumbotron-wx-%s.json' % key[0]) if disk else None
    with GL: lk = LK.setdefault(key, threading.Lock())
    with lk:
        h = KEEP.get(key)
        if h is None:
            h = {'at': 0, 'try': 0, 'd': None}
            if path:
                try:
                    q = json.load(open(path))
                    if q.get('key') == list(key): h.update(at=q['at'], d=q['d'])
                except Exception: pass
            KEEP[key] = h
        now = time.time()
        if now - h['at'] > ttl and now - h['try'] > wait:
            h['try'] = now
            try:
                h['d'] = make(); h['at'] = now
                if path:
                    with open(path + '.tmp', 'w') as f: json.dump({'key': list(key), 'at': now, 'd': h['d']}, f)
                    os.replace(path + '.tmp', path)
            except Exception as e:
                h['why'] = str(e)[:160]; say('weather %s: %s' % (key[0], h['why']))
                if '429' in h['why']: h['try'] = now + 900
        if h['d'] is None or now - h['at'] > stale: return {'why': h.get('why') or 'no answer yet', 'at': 0}
        return {'d': h['d'], 'at': h['at']}

# ---- the country: temperature, wind and storm fuel on a grid ----
LATS = [24 + 2 * i for i in range(14)]; LONS = [-127 + 2.5 * i for i in range(26)]
CITY = [('Seattle', 47.61, -122.33), ('San Francisco', 37.77, -122.42), ('Los Angeles', 34.05, -118.24), ('Phoenix', 33.45, -112.07), ('Denver', 39.74, -104.99), ('Dallas', 32.78, -96.80), ('Minneapolis', 44.98, -93.27), ('Chicago', 41.88, -87.63), ('Atlanta', 33.75, -84.39), ('Miami', 25.77, -80.19), ('New York', 40.71, -74.01), ('Boston', 42.36, -71.06), ('Billings', 45.78, -108.50), ('St. Louis', 38.63, -90.20)]
def _grid():
    P = [(a, b) for a in LATS for b in LONS]; now = time.time(); T = None; out = {'t': [], 'temp': [], 'u': [], 'v': [], 'cape': []}; rows = []; flat = True
    for i in range(0, len(P), 91):
        part = P[i:i + 91]
        q = {'latitude': ','.join('%g' % p[0] for p in part), 'longitude': ','.join('%g' % p[1] for p in part), 'hourly': 'temperature_2m,wind_speed_10m,wind_direction_10m,cape', 'temperature_unit': 'fahrenheit', 'wind_speed_unit': 'mph', 'timeformat': 'unixtime', 'timezone': 'GMT', 'forecast_days': 3}
        j = None
        if flat:      # the height of the whole square, not of one mountain or valley inside it
            try: j = ask(METEO, dict(q, elevation=','.join(['nan'] * len(part))), 25)
            except Exception: flat = False
        if j is None: j = ask(METEO, q, 25)
        if not isinstance(j, list) or len(j) != len(part): raise ValueError('the map answer has the wrong size')
        rows += [x['hourly'] for x in j]
    T = rows[0]['time']; k0 = max([k for k, t in enumerate(T) if t <= now + 900] or [0]); idx = [k0 + 3 * n for n in range(9) if k0 + 3 * n < len(T)]
    if sum(r['temperature_2m'][k0] is None for r in rows) > 40: raise ValueError('the map answer is full of holes')
    f = lambda v: None if v is None else round(v, 1)
    out['t'] = [T[k] for k in idx]; out['temp'] = [[f(r['temperature_2m'][k]) for r in rows] for k in idx]
    for r in rows:
        s, d = r['wind_speed_10m'][k0] or 0, math.radians(r['wind_direction_10m'][k0] or 0)
        out['u'].append(round(-s * math.sin(d), 1)); out['v'].append(round(-s * math.cos(d), 1)); out['cape'].append(round(max([r['cape'][k] or 0 for k in range(k0, min(len(T), k0 + 24))])))
    j = ask(METEO, {'latitude': ','.join('%g' % c[1] for c in CITY), 'longitude': ','.join('%g' % c[2] for c in CITY), 'hourly': 'temperature_2m,wind_speed_10m', 'temperature_unit': 'fahrenheit', 'wind_speed_unit': 'mph', 'timeformat': 'unixtime', 'timezone': 'GMT', 'forecast_days': 3}, 25)
    out['city'] = [{'n': c[0], 'lat': c[1], 'lon': c[2], 'temp': [f(x['hourly']['temperature_2m'][k]) for k in idx], 'wind': f(x['hourly']['wind_speed_10m'][k0])} for c, x in zip(CITY, j)]
    out.update(lat0=LATS[0], dlat=2, nlat=len(LATS), lon0=LONS[0], dlon=2.5, nlon=len(LONS)); return out
def grid(): return kept(('grid',), 3 * 3600, 9 * 3600, _grid, 600, True)

# ---- radar ----
USA = lambda la, lo: 24 < la < 50 and -126 < lo < -66
def box(v, la, lo):
    if v == 'us': return (-126.5, 23.5, -65.5, 50.5), 1342, 594
    w = 5.4; h = w * 600 / 1024 * math.cos(math.radians(la)); return (lo - w / 2, la - h / 2, lo + w / 2, la + h / 2), 1024, 600
RIMG = {}; RBAD = {}
def _wms(src, b, w, h, t):
    q = {'SERVICE': 'WMS', 'VERSION': '1.1.1', 'REQUEST': 'GetMap', 'LAYERS': 'nexrad-n0q-wmst' if src == 'iem' else 'conus_bref_qcd', 'STYLES': '', 'SRS': 'EPSG:4326', 'BBOX': '%.3f,%.3f,%.3f,%.3f' % b, 'WIDTH': w, 'HEIGHT': h, 'FORMAT': 'image/png', 'TRANSPARENT': 'true'}
    if src == 'iem': q['TIME'] = time.strftime('%Y-%m-%dT%H:%M:00Z', time.gmtime(t))
    p = get((IEM if src == 'iem' else NOAA) + '?' + urllib.parse.urlencode(q, safe=',:/'), UA, 25)[0]
    if p[:8] != b'\x89PNG\r\n\x1a\n': raise ValueError('the radar answer is not a picture')
    return p
def radar_times(v):
    a = int((time.time() - 540) // 300 * 300); s = 1200 if v == 'us' else 600
    return [a - s * i for i in range(9, -1, -1)] if v == 'us' else [a - s * i for i in range(8, -1, -1)]
def radar_img(v, la, lo, t, src='iem'):
    b, w, h = box(v, la, lo); t = int(t)
    if src == 'noaa': t = int(time.time() // 300 * 300)
    k = (v, src, '%.2f,%.2f' % (la, lo) if v != 'us' else '', t)
    if k in RIMG: return RIMG[k]
    if time.time() - RBAD.get(k, 0) < 60: raise ValueError('asked a moment ago')
    try: RIMG[k] = _wms(src, b, w, h, t)
    except Exception as e: RBAD[k] = time.time(); say('radar: %s' % str(e)[:140]); raise
    for q in sorted(RIMG, key=lambda q: q[3])[:-46]: RIMG.pop(q, None)
    for q in [q for q in RBAD if time.time() - RBAD[q] > 3600]: RBAD.pop(q, None)
    return RIMG[k]
def radar(v, la, lo): b, w, h = box(v, la, lo); return {'times': radar_times(v), 'box': b, 'w': w, 'h': h}

# ---- hurricanes ----
def _kml(url):
    b = get(url, UA, 20)[0]
    if b[:2] == b'PK':
        z = zipfile.ZipFile(io.BytesIO(b)); b = z.read([n for n in z.namelist() if n.lower().endswith('.kml')][0])
    return b.decode('utf-8', 'replace')
def _pts(s): return [[round(float(x), 2) for x in p.split(',')[:2]] for p in s.split() if p.count(',') >= 1]
def _storms():
    out = []
    for s in json.loads(get(NHC, UA, 20)[0]).get('activeStorms') or []:
        if not str(s.get('id', '')).lower().startswith('al'): continue           # the Atlantic: the ones that can come here
        num = lambda *K: next((float(s[k]) for k in K if isinstance(s.get(k), (int, float))), None)
        o = {'name': str(s.get('name') or ''), 'cls': str(s.get('classification') or ''), 'kt': int(float(s.get('intensity') or 0)), 'lat': num('latitudeNumeric', 'latitude_numeric'), 'lon': num('longitudeNumeric', 'longitude_numeric'), 'dir': num('movementDir'), 'mph': num('movementSpeed'), 'at': str(s.get('lastUpdate') or ''), 'track': [], 'cone': []}
        for k, neg in (('lat', 'S'), ('lon', 'W')):
            if o[k] is None:
                m = re.match(r'([\d.]+)\s*([NSEW])', str(s.get('latitude' if k == 'lat' else 'longitude') or ''))
                if m: o[k] = float(m.group(1)) * (-1 if m.group(2) == neg else 1)
        if o['lat'] is None or o['lon'] is None: continue
        try:
            for pm in re.findall(r'<Placemark\b.*?</Placemark>', _kml((s.get('forecastTrack') or {})['kmzFile']), re.S):
                p = re.search(r'<Point\b.*?<coordinates>(.*?)</coordinates>', pm, re.S); v = re.search(r'Valid at:\s*(?:<[^>]+>\s*)*([^<]+)', pm); w = re.search(r'Maximum Wind:\s*(?:<[^>]+>\s*)*(\d+)\s*(?:knots|kt)', pm, re.I)
                if p and _pts(p.group(1)): o['track'].append({'p': _pts(p.group(1))[0], 'when': ' '.join(v.group(1).split()) if v else '', 'kt': int(w.group(1)) if w else None})
        except Exception as e: say('hurricane track: %s' % str(e)[:140])
        try:
            m = re.search(r'<Polygon\b.*?<outerBoundaryIs>.*?<coordinates>(.*?)</coordinates>', _kml((s.get('trackCone') or {})['kmzFile']), re.S); o['cone'] = _pts(m.group(1)) if m else []
            o['cone'] = o['cone'][::max(1, len(o['cone']) // 400)]
        except Exception as e: say('hurricane cone: %s' % str(e)[:140])
        out.append(o)
    return out
def storms(): return kept(('storms',), 1800, 9 * 3600, _storms, 300)

# ---- the hottest and the coldest place, from real thermometers at airports ----
def _spots():
    b = get(METAR, UA, 40)[0]; b = gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b
    L = b.decode('utf-8', 'replace').splitlines(); i = next(i for i, l in enumerate(L) if l.startswith('raw_text')); now = time.time(); S = []
    for r in csv.DictReader(L[i:]):
        try:
            sid, la, lo, c = r['station_id'], float(r['latitude']), float(r['longitude']), float(r['temp_c'])
            at = datetime.datetime.fromisoformat(r['observation_time'].replace('Z', '+00:00')).timestamp()
        except Exception: continue
        if sid[:1] == 'K' and USA(la, lo) and now - at < 5400 and -55 < c < 53: S.append((c * 1.8 + 32, sid, la, lo, at))
    S = list({s[1]: s for s in sorted(S, key=lambda s: s[4])}.values())
    if len(S) < 300: raise ValueError('only %d thermometers answered' % len(S))
    def ok(s):      # one broken thermometer must not win: its neighbors have to be within reach
        N = sorted((abs(s[2] - q[2]) + abs(s[3] - q[3]) * .77, q[0]) for q in S if q[1] != s[1] and abs(s[2] - q[2]) < 2.5 and abs(s[3] - q[3]) < 3)[:6]
        return len(N) >= 2 and min(abs(n[1] - s[0]) for n in N) < 14 and abs(sorted(n[1] for n in N)[len(N) // 2] - s[0]) < 32
    S.sort(); lo = next(s for s in S if ok(s)); hi = next(s for s in reversed(S) if ok(s))
    f = lambda s: {'temp': round(s[0]), 'id': s[1], 'lat': s[2], 'lon': s[3], 'at': s[4]}
    return {'cold': f(lo), 'hot': f(hi), 'n': len(S)}
def spots(): return kept(('spots',), 1200, 3 * 3600, _spots, 300)

# ---- your own house: air pressure, the four big forecasts, and how good each one was ----
MODELS = (('ecmwf_ifs025', 'Europe'), ('gfs_seamless', 'United States'), ('icon_seamless', 'Germany'), ('gem_seamless', 'Canada'))
def pick(h, var, m): return h.get(var + '_' + m) or []
def _press(la, lo):
    h = ask(METEO, {'latitude': '%.3f' % la, 'longitude': '%.3f' % lo, 'hourly': 'pressure_msl,cape', 'timeformat': 'unixtime', 'timezone': 'auto', 'past_days': 1, 'forecast_days': 3})['hourly']
    P = [[t, round(p * .02953, 3), round(c or 0)] for t, p, c in zip(h['time'], h['pressure_msl'], h['cape']) if p is not None]
    if len(P) < 40: raise ValueError('no pressure numbers')
    return P
def press(la, lo): return kept(('press', '%.2f,%.2f' % (la, lo)), 3600, 9 * 3600, lambda: _press(la, lo))
def _battle(la, lo):
    D = ask(METEO, {'latitude': '%.3f' % la, 'longitude': '%.3f' % lo, 'daily': 'temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum', 'models': ','.join(m for m, _ in MODELS), 'temperature_unit': 'fahrenheit', 'precipitation_unit': 'inch', 'timezone': 'auto', 'forecast_days': 4})
    d = D['daily']; cm = 1 if (D.get('daily_units') or {}).get('snowfall_sum_gfs_seamless', 'inch') == 'inch' else .3937; out = []
    for m, n in MODELS:
        A = [pick(d, v, m) for v in ('temperature_2m_max', 'temperature_2m_min', 'precipitation_sum', 'snowfall_sum')]
        if len(A[0]) > 1 and A[0][1] is not None: out.append({'n': n, 'days': [[A[0][i], A[1][i] if A[1] else None, A[2][i] if A[2] else None, (A[3][i] * cm if A[3] and A[3][i] is not None else None)] for i in range(len(A[0]))]})
    if len(out) < 2: raise ValueError('only %d forecasts answered' % len(out))
    return {'time': d['time'], 'm': out}
def battle(la, lo): return kept(('battle', '%.2f,%.2f' % (la, lo)), 2 * 3600, 9 * 3600, lambda: _battle(la, lo))
def _report(la, lo):
    j = ask(PREV, {'latitude': '%.3f' % la, 'longitude': '%.3f' % lo, 'hourly': 'temperature_2m,temperature_2m_previous_day1', 'models': ','.join(m for m, _ in MODELS), 'temperature_unit': 'fahrenheit', 'timeformat': 'unixtime', 'timezone': 'auto', 'past_days': 10, 'forecast_days': 1}, 25)
    off = j.get('utc_offset_seconds') or 0; T = j['hourly']['time']; day = lambda t: int((t + off) // 86400); today = day(time.time()); real = {}; src = ''
    try:            # what really happened: the nearest airport's thermometer
        st = json.loads(get(NWS + '/points/%.3f,%.3f/stations' % (la, lo), dict(UA, Accept='application/geo+json'), 15)[0])['features'][0]['properties']
        a = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime((today - 7) * 86400 - off))
        o = json.loads(get(NWS + '/stations/%s/observations?limit=500&start=%s' % (urllib.parse.quote(st['stationIdentifier']), a), dict(UA, Accept='application/geo+json'), 25)[0])['features']; X = {}
        for f in o:
            q = f['properties']; c = (q.get('temperature') or {}).get('value')
            if c is None: continue
            t = datetime.datetime.fromisoformat(q['timestamp'].replace('Z', '+00:00')).timestamp(); X.setdefault(day(t), {}).setdefault(int((t + off) % 86400 // 3600), []).append(c * 1.8 + 32)
        real = {d: max(max(v) for v in H.values()) for d, H in X.items() if len(H) >= 20}; src = st.get('name') or st['stationIdentifier']
    except Exception as e: say('report card thermometer: %s' % str(e)[:140])
    real = {d: v for d, v in real.items() if today - 7 <= d < today}
    if len(real) < 4: raise ValueError('not enough real highs yet')
    out = []
    for m, n in MODELS:
        F = {}
        for t, v in zip(T, pick(j['hourly'], 'temperature_2m_previous_day1', m)):
            if v is not None: F.setdefault(day(t), []).append(v)
        D = [abs(max(F[d]) - real[d]) for d in real if len(F.get(d, [])) >= 22]
        if len(D) >= 4: out.append({'n': n, 'off': round(sum(D) / len(D), 1), 'days': len(D)})
    if len(out) < 2: raise ValueError('not enough old forecasts')
    return {'m': sorted(out, key=lambda q: q['off']), 'at': src}
def report(la, lo): return kept(('report', '%.2f,%.2f' % (la, lo)), 6 * 3600, 30 * 3600, lambda: _report(la, lo), 900)

# ---- this day in history: every day since 1940, asked for once, slowly, and then kept on the Pi ----
HIST = os.path.join(HOME, '.jumbotron-wx-history.json'); HRUN = {'on': False, 'why': '', 'next': 0}
def _hist(la, lo, key):
    try:
        A = {}; y1 = time.gmtime().tm_year - 1; Y = 1940; pause = float(E('JUMBO_HPAUSE', '75'))
        while Y <= y1:
            Z = min(Y + 9, y1); d = ask(ARCH, {'latitude': '%.2f' % la, 'longitude': '%.2f' % lo, 'start_date': '%d-01-01' % Y, 'end_date': '%d-12-31' % Z, 'daily': 'temperature_2m_max,temperature_2m_min,snowfall_sum', 'temperature_unit': 'fahrenheit', 'precipitation_unit': 'inch', 'timezone': 'auto'}, 60); u = 1 if (d.get('daily_units') or {}).get('snowfall_sum', 'inch') == 'inch' else .3937; d = d['daily']
            for t, h, l, s in zip(d['time'], d['temperature_2m_max'], d['temperature_2m_min'], d['snowfall_sum']):
                r = A.setdefault(t[5:], {'hi': None, 'lo': None, 'sn': None, 'sum': 0, 'n': 0}); y = int(t[:4])
                if h is not None:
                    r['sum'] += h; r['n'] += 1
                    if r['hi'] is None or h > r['hi'][0]: r['hi'] = [round(h), y]
                if l is not None and (r['lo'] is None or l < r['lo'][0]): r['lo'] = [round(l), y]
                if s and s * u >= .5 and (r['sn'] is None or s * u > r['sn'][0]): r['sn'] = [round(s * u, 1), y]
            Y = Z + 1
            if Y <= y1: time.sleep(pause)
        D = {k: {'hi': r['hi'], 'lo': r['lo'], 'sn': r['sn'], 'avg': round(r['sum'] / r['n'])} for k, r in A.items() if r['n'] and r['hi'] and r['lo']}
        if len(D) < 360: raise ValueError('history came back short')
        with open(HIST + '.tmp', 'w') as f: json.dump({'key': key, 'to': y1, 'at': time.time(), 'days': D}, f)
        os.replace(HIST + '.tmp', HIST)
    except Exception as e: HRUN['why'] = str(e)[:160]; HRUN['next'] = time.time() + 6 * 3600; say('weather history: %s' % HRUN['why'])
    finally: HRUN['on'] = False
def history(la, lo):
    key = '%.1f,%.1f' % (la, lo); j = None
    try: j = json.load(open(HIST))
    except Exception: pass
    good = j and j.get('key') == key
    if (not good or j.get('to', 0) < time.gmtime().tm_year - 1) and not HRUN['on'] and time.time() > HRUN['next']: HRUN['on'] = True; threading.Thread(target=_hist, args=(la, lo, key), daemon=True).start()
    if not good: return {'why': 'collecting' if HRUN['on'] else HRUN['why'], 'at': 0}
    q = j['days'].get(time.strftime('%m-%d')); return {'d': dict(q, md=time.strftime('%m-%d')), 'at': j['at']} if q else {'why': 'nothing for today', 'at': 0}

# ---- the air above the house, for the side view of the planes ----
LEV = (1000, 925, 850, 700, 600, 500, 400, 300, 250, 200, 150)
def _aloft(la, lo):
    j = ask(METEO, {'latitude': '%.3f' % la, 'longitude': '%.3f' % lo, 'hourly': ','.join('%s_%dhPa' % (v, p) for p in LEV for v in ('temperature', 'wind_speed', 'wind_direction', 'geopotential_height')) + ',temperature_2m,freezing_level_height,cloud_cover_low,cloud_cover_mid,cloud_cover_high', 'temperature_unit': 'fahrenheit', 'wind_speed_unit': 'mph', 'timeformat': 'unixtime', 'timezone': 'GMT', 'forecast_days': 1})
    h, u = j['hourly'], j.get('hourly_units') or {}; k = max([i for i, t in enumerate(h['time']) if t <= time.time() + 900] or [0]); ft = lambda v, n: None if v is None else v * (1 if str(u.get(n, 'm')).startswith('f') else 3.28084); L = []
    for p in LEV:
        z, t, s, d = (h.get('%s_%dhPa' % (v, p)) or [None] * (k + 1) for v in ('geopotential_height', 'temperature', 'wind_speed', 'wind_direction'))
        if z[k] is not None and t[k] is not None: L.append([round(ft(z[k], 'geopotential_height_%dhPa' % p)), round(t[k]), round(s[k] or 0), round(d[k] or 0)])
    if len(L) < 6: raise ValueError('not enough heights')
    g = lambda n: (h.get(n) or [None] * (k + 1))[k]; fz = ft(g('freezing_level_height'), 'freezing_level_height')
    return {'L': sorted(L), 'ground': g('temperature_2m'), 'freeze': None if fz is None else round(fz), 'cloud': [g('cloud_cover_low'), g('cloud_cover_mid'), g('cloud_cover_high')]}
def aloft(la, lo): return kept(('aloft', '%.2f,%.2f' % (la, lo)), 3600, 6 * 3600, lambda: _aloft(la, lo))
