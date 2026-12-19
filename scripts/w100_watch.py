#!/usr/bin/env python3
"""W100 office-temp watcher: append every state change of the new Aqara W100
(office) to a local CSV, for trend analysis (is it stabilizing or really dropping?).

Run standalone:  python3 w100_watch.py
Cron wrapper just runs this; it no-ops when nothing changed.
"""
import csv, json, os, time, urllib.request, datetime

# Paths derive from the running user's home (was hardcoded to /Users/openclaw,
# which no longer exists -> FileNotFoundError, 2026-12-18).
_HOME = os.path.expanduser('~')
TOK = open(os.path.join(_HOME, '.hermes/secrets/homeassistant.txt')).read().strip().splitlines()[-1].strip()
# The bare "homeassistant" name has started resolving to the PUBLIC
# tranquillo.casa IP (no HA on 8123 -> ECONNREFUSED). Try the LAN candidates
# in order and use the first one that actually serves /api/states with our
# token. Keep the bare name first so it still wins when LAN split-horizon DNS
# is healthy.
CANDIDATES = ['homeassistant', 'homeassistant.tranquillo.casa', '192.168.1.221']
OUT = os.path.join(_HOME, '.hermes/cache/w100_office_watch.csv')
STATE = os.path.join(_HOME, '.hermes/cache/w100_watch.state')

def _probe(host):
    r = urllib.request.Request('http://%s:8123/api/states' % host,
                               headers={'Authorization': 'Bearer ' + TOK})
    ents = {e['entity_id']: e for e in json.loads(urllib.request.urlopen(r, timeout=10).read())}
    return 'sensor.office_w100_temperature' in ents

def pick_host():
    for host in CANDIDATES:
        try:
            if _probe(host):
                return 'http://%s:8123' % host
        except Exception:
            continue
    raise RuntimeError('no reachable Home Assistant in %s' % CANDIDATES)

def get(path, base):
    r = urllib.request.Request(base + path, headers={'Authorization': 'Bearer ' + TOK})
    return urllib.request.urlopen(r, timeout=30).read()

def main():
    base = pick_host()
    ents = {e['entity_id']: e for e in json.loads(get('/api/states', base))}
    t = ents.get('sensor.office_w100_temperature', {}).get('state', '')
    h = ents.get('sensor.office_w100_humidity', {}).get('state', '')
    b = ents.get('sensor.office_w100_battery', {}).get('state', '')
    now = datetime.datetime.now(datetime.timezone.utc)
    row = (now.isoformat(), t, h, b)
    prev = None
    if os.path.exists(STATE):
        try:
            prev = json.load(open(STATE))
        except Exception:
            prev = None
    if prev == row:
        print('no change (last:', t, 'F)')
        return
    new = not os.path.exists(OUT)
    with open(OUT, 'a', newline='') as f:
        w = csv.writer(f)
        if new:
            w.writerow(['ts_utc', 'temp_f', 'humidity_pct', 'battery_pct'])
        w.writerow(row)
    json.dump(row, open(STATE, 'w'))
    # trend so far
    rows = list(csv.DictReader(open(OUT)))
    pts = [(datetime.datetime.fromisoformat(r['ts_utc']), float(r['temp_f']))
           for r in rows if r['temp_f'] not in ('', 'unavailable', 'unknown')]
    if len(pts) >= 2:
        last2 = [p for p in pts if p[0] >= now - datetime.timedelta(hours=2)]
        lo, hi = min(x for _, x in last2), max(x for _, x in last2)
        # include dates: the full window spans many days and HH:MM:SS alone
        # looked like a 1-hour window (misread on 2026-10-20).
        print(f'recorded {len(pts)} pts | now {t} F | '
              f'last2h: {last2[0][0].isoformat()[5:16]} -> {last2[-1][0].isoformat()[5:16]} UTC, '
              f'{len(last2)} pts, min {lo:.1f} max {hi:.1f} (range {hi-lo:.2f} F) | '
              f'full: {pts[0][0].isoformat()[5:16]} -> {pts[-1][0].isoformat()[5:16]} UTC, '
              f'change {pts[-1][1]-pts[0][1]:+.2f} F')
    else:
        print(f'recorded first pt: {t} F')

if __name__ == '__main__':
    main()
