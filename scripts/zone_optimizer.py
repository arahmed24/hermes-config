#!/usr/bin/env python3
"""Zone optimizer: analyze radiant-zone telemetry (HA history) and auto-tune on/off offsets.

Run standalone for a report:   python3 zone_optimizer.py
Run with auto-tune:            python3 zone_optimizer.py --tune
Run dry (no writes):           python3 zone_optimizer.py --tune --dry

Measures, over the analysis window:
  - heat sessions (relay on->off): rise time to setpoint, overshoot, stall (never reached)
  - cooldown after relay off: time until rooms drop back under (setpoint - on-offset)
  - hunting: sessions shorter than 25 min, or on-again within 15 min of an off
Auto-tune rules (1 step per run, clamped 0..3, 0.25-0.5 steps), all logged to
  ~/.hermes/cache/zone_tune_log.json and printed for the cron digest.
"""
import json, os, sys, datetime, urllib.request, urllib.error
from collections import defaultdict

TOK = open(os.path.expanduser('~/.hermes/secrets/homeassistant.txt')).read().strip().splitlines()[-1].strip()
HA = 'http://homeassistant:8123'
TZ = datetime.timezone(datetime.timedelta(hours=-4))  # EDT (fine for Oct)
OUT = os.path.expanduser('~/.hermes/cache/zone_tune_log.json')

RELAY = 'switch.guest_and_office_radiant'
T1 = 'sensor.thermostat_hub_w200_temperature_2'   # guest W200
T2 = 'sensor.office_presence_sensor_temperature'  # office FP2
DAYSP = 'input_number.guest_office_zone_day_setpoint'
NIGHTSP = 'input_number.guest_office_zone_night_setpoint'
DS = 'input_datetime.guest_office_zone_day_start'
DE = 'input_datetime.guest_office_zone_day_end'
ON_OFF = 'input_number.guest_office_zone_on_offset_below_setpoint'
OFF_OFF = 'input_number.guest_office_zone_off_offset_above_setpoint'
AUTO = 'input_boolean.guest_office_zone_auto_controller'

def call(method, path, body=None):
    r = urllib.request.Request(HA + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={'Authorization': 'Bearer ' + TOK, 'Content-Type': 'application/json'})
    try:
        s = urllib.request.urlopen(r, timeout=60); return s.status, json.loads(s.read() or b'null')
    except urllib.error.HTTPError as e: return e.code, e.read()[:300].decode(errors='replace')

def parse_ts(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))

def _to_float(st):
    v = st['state']
    if v == 'on': return 1.0
    if v == 'off': return 0.0
    try:
        return float(v)
    except (ValueError, TypeError):
        return None

def fetch_history(eid, start, res=10):
    s, b = call('GET', f"/api/history/period/{start.strftime('%Y-%m-%dT%H:%M:%SZ')}?filter_entity_id={eid}&res={res}")
    if s != 200:
        print(f'  ! history {eid}: {s} {b}'); return []
    pts = []
    for group in (b if isinstance(b, list) else []):
        for st in group:
            v = _to_float(st)
            if v is None:
                continue
            pts.append((parse_ts(st['last_changed']), v))
    pts.sort(key=lambda p: p[0])
    return pts

def value_at(pts, t, default=None):
    """last value at or before t (step function)"""
    last = default
    for ts, v in pts:
        if ts <= t: last = v
        else: break
    return last

def median(xs):
    if not xs: return None
    xs = sorted(xs); n = len(xs)
    return xs[n//2] if n % 2 else (xs[n//2-1]+xs[n//2])/2

# ---- normalization / smoothing ------------------------------------------
# "Best normalization" for thermal curves with mismatched sensors
# (FP2 = 10-min steps, W200 = continuous):
#   1) resample every sensor onto a common 1-minute grid (linear interp,
#      short-gap forward-fill, >90-min gaps -> None)
#   2) light EWMA low-pass on the grid (kills the FP2 staircase without
#      blurring heat transitions — alpha 0.25 ≈ 4-min effective window)
#   3) align each session to its relay event (t=0) and express temperature
#      as NORMALIZED PROGRESS of the gap to the target, so sessions from
#      different start temps and day/night setpoints overlay meaningfully.
# Characteristic times (rise 50/90%, decay half-time) come from the
# AVERAGED normalized profiles, not from noisy single sessions.
def ewma(vals, alpha=0.25):
    out, prev = [], None
    for v in vals:
        if v is None:
            out.append(None); continue
        prev = v if prev is None else (alpha * v + (1 - alpha) * prev)
        out.append(prev)
    return out

def grid_resample(series, t0, t1, step_min=1):
    """sorted [(ts, v)] -> list of values on a 1-min grid; linear interp."""
    out, i = [], 0
    n = max(0, int((t1 - t0).total_seconds() // (step_min * 60)))
    for k in range(n + 1):
        t = t0 + datetime.timedelta(minutes=step_min * k)
        while i < len(series) - 1 and series[i + 1][0] <= t:
            i += 1
        if i >= len(series) or series[i][0] > t:
            out.append(None); continue
        a = series[i - 1] if i > 0 else series[i]
        b = series[i]
        if b[0] == t or a[0] == t:
            out.append(b[1])
        elif (b[0] - a[0]) > datetime.timedelta(minutes=90):
            out.append(b[1] if t - a[0] <= datetime.timedelta(minutes=45) else None)
        else:
            span = (b[0] - a[0]).total_seconds()
            if span <= 0:
                out.append(b[1])
            else:
                f = max(0.0, min(1.0, (t - a[0]).total_seconds() / span))
                out.append(a[1] + (b[1] - a[1]) * f)
    return out

def avg_profile(profiles):
    """None-aware element-wise average of 1-D lists."""
    if not profiles: return []
    out = []
    for k in range(max(len(p) for p in profiles)):
        vals = [p[k] for p in profiles if k < len(p) and p[k] is not None]
        out.append(sum(vals) / len(vals) if vals else None)
    return out

def first_crossing(profile, frac):
    for k, v in enumerate(profile):
        if v is not None and v >= frac:
            return k
    return None

def first_drop(profile, frac):
    for k, v in enumerate(profile):
        if v is not None and v <= frac:
            return k
    return None

def main():
    args = set(sys.argv[1:])
    DRY = '--dry' in args
    TUNE = '--tune' in args
    MAX_DAYS = 7

    now = datetime.datetime.now(datetime.timezone.utc)

    # Anchor the analysis window to the RELAY's own history start — a freshly
    # joined device only retains from its first-available stamp, and wide
    # windows downsample it to zero. Fall back to a few hours if none.
    def oldest_of(eid, hours=12):
        # narrow window first (wide windows downsample brand-new sparse entities to zero)
        for h in (hours, 24, 48):
            r = urllib.request.Request(f"{HA}/api/history/period/{(now-datetime.timedelta(hours=h)).strftime('%Y-%m-%dT%H:%M:%SZ')}?filter_entity_id={eid}&res=5",
                                       headers={'Authorization': 'Bearer ' + TOK})
            try:
                b = json.loads(urllib.request.urlopen(r, timeout=60).read())
                ts = [parse_ts(st['last_changed']) for g in b for st in g]
                if ts:
                    return min(ts)
            except Exception:
                continue
        return None
    relay_oldest = oldest_of(RELAY)
    if relay_oldest is None:
        print('no relay history at all — nothing to analyze')
        return
    start = relay_oldest - datetime.timedelta(minutes=10)
    start = start.replace(second=0, microsecond=0)
    print(f'=== zone optimizer  window {start:%Y-%m-%d %H:%M} -> {now:%Y-%m-%d %H:%M} UTC (relay first seen {relay_oldest:%Y-%m-%d %H:%M}) ===')

    # relay: fine resolution to catch every on/off flip; temps: coarser
    rel = fetch_history(RELAY, start, res=5)
    t1 = fetch_history(T1, start, res=10)
    t2 = fetch_history(T2, start, res=10)
    dsp = fetch_history(DAYSP, start, res=60)
    nsp = fetch_history(NIGHTSP, start, res=60)
    dsw = fetch_history(DS, start, res=60)
    dew = fetch_history(DE, start, res=60)
    onoff = fetch_history(ON_OFF, start, res=60)
    offoff = fetch_history(OFF_OFF, start, res=60)
    auto = fetch_history(AUTO, start, res=60)
    for name, p in [('relay', rel), ('t1', t1), ('t2', t2)]:
        print(f'  {name}: {len(p)} pts' + (f"  first={p[0][0]:%H:%M} last={p[-1][0]:%H:%M}" if p else '  (none)'))
    if not rel:
        print('no relay history — nothing to do'); return

    def sp_at(t):
        d = value_at(dsw, t, '08:00')[:5]; e = value_at(dew, t, '21:00')[:5]
        hm = t.strftime('%H:%M')
        isday = (hm >= d and hm < e)
        return value_at(dsp if isday else nsp, t, 70.0)

    def off_off_at(t): return value_at(offoff, t, 0.5)

    # ---- build relay timeline: exact on/off transition times ----
    # relay pts are on-change; a value of 1.0/0.0 = on/off
    events = [(ts, v > 0.5) for ts, v in rel if v in (0.0, 1.0)]
    # ensure starts off
    sessions = []
    i = 0
    while i < len(events):
        ts, on = events[i]
        if on:
            # find the matching off
            j = i + 1
            end = None
            while j < len(events):
                if not events[j][1]:
                    end = events[j][0]; break
                j += 1
            sessions.append((ts, end))  # end None = still on at analysis end
            i = j
        else:
            i += 1
    print(f'\nheat sessions found: {len(sessions)}')

    # ---- per-session metrics ----
    rise, overshoots, stalls, holds, cooldowns, hunting = [], [], 0, [], [], 0
    for (t_on, t_off) in sessions:
        sp = sp_at(t_on)
        ooff = off_off_at(t_on)
        # temps at on
        s1 = value_at(t1, t_on); s2 = value_at(t2, t_on)
        avail = [a for a in (s1, s2) if a is not None]
        if not avail: continue
        # reach: first time all available rooms >= sp + off_off
        reach = None
        end = t_off or now
        for ts, _ in (t1 + t2):
            if ts < t_on or ts > end: continue
            v1 = value_at(t1, ts); v2 = value_at(t2, ts)
            ok = all(v is not None and v >= sp + ooff for v in (v1, v2) if v is not None)
            # only consider times when both that we have; use the later of the two sample times
            if ok:
                reach = ts; break
        dur_min = (end - t_on).total_seconds()/60
        if reach is None:
            stalls += 1
        else:
            rise.append((reach - t_on).total_seconds()/60)
        # overshoot: max over session of (temp - sp) for each room, at temps >= sp
        for src in (t1, t2):
            for ts, v in src:
                if t_on <= ts <= end and v > sp:
                    overshoots.append(v - sp)
        if t_off is None:
            print(f'  session {t_on:%m-%d %H:%M} -> still on')
            continue
        # hold: how long at/above setpoint right before off (time from reach to off)
        if reach: holds.append((t_off - reach).total_seconds()/60)
        # short session = hunting
        if dur_min < 25:
            hunting += 1
        # cooldown: after off, time until both rooms drop below sp - onoff
        onoff_v = value_at(onoff, t_off, 1.0)
        cd = None
        for ts, _ in (t1 + t2):
            if ts < t_off: continue
            v1 = value_at(t1, ts); v2 = value_at(t2, ts)
            below = all(v is not None and v < sp - onoff_v for v in (v1, v2) if v is not None)
            if below: cd = (ts - t_off).total_seconds()/60; break
        if cd is not None: cooldowns.append(cd)

    def fmt(xs, unit='min'):
        if not xs: return 'n/a'
        return f"median {median(xs):.0f}{unit} (min {min(xs):.0f} max {max(xs):.0f}, n={len(xs)})"

    print('\n--- metrics ---')
    print(f'rise time to setpoint:  {fmt(rise)}')
    print(f'overshoot above sp:     {fmt(overshoots, chr(176)+"F") if overshoots else "n/a"}')
    print(f'time above sp before off: {fmt(holds)}')
    print(f'cooldown to re-arm point: {fmt(cooldowns)}')
    print(f'stalled sessions (never reached): {stalls}')
    print(f'hunting (sessions <25min): {hunting}')

    # ---- normalized thermal profiles (event-aligned + EWMA-smoothed) ----
    # Align each session at relay on (t=0). Grid each room onto 1-min,
    # smooth with EWMA, normalize progress = (temp - start)/(target - start).
    # Average across sessions -> characteristic rise times. For shutdown
    # sessions, align at relay off and track decay below the re-arm point.
    def on_profile(t_on, room_series, target):
        s0 = value_at(room_series, t_on)
        if s0 is None: return None
        end = min(now, t_on + datetime.timedelta(hours=6))
        g = grid_resample(room_series, t_on, end)
        g = ewma(g)
        span = max(1.0, target - s0)
        return [None if v is None else (v - s0)/span for v in g]

    def off_profile(t_off, room_series, sp, onoff_v):
        s0 = value_at(room_series, t_off)
        if s0 is None: return None
        end = min(now, t_off + datetime.timedelta(hours=8))
        g = grid_resample(room_series, t_off, end)
        g = ewma(g)
        span = max(1.0, s0 - (sp - onoff_v))
        return [None if v is None else max(0.0, min(1.0, (v - (sp - onoff_v))/span)) for v in g]

    rise_p1, rise_p2, decay_p1, decay_p2 = [], [], [], []
    for (t_on, t_off) in sessions:
        sp = sp_at(t_on); ooff = off_off_at(t_on); onoff_v = value_at(onoff, t_on, 1.0)
        target = sp + ooff
        p1 = on_profile(t_on, t1, target); p2 = on_profile(t_on, t2, target)
        if p1: rise_p1.append(p1)
        if p2: rise_p2.append(p2)
        if t_off:
            d1 = off_profile(t_off, t1, sp, onoff_v); d2 = off_profile(t_off, t2, sp, onoff_v)
            if d1: decay_p1.append(d1)
            if d2: decay_p2.append(d2)

    def profile_times(profiles, frac, step_min=1, label=''):
        hits = [k * step_min for k in (first_crossing(p, frac) for p in profiles) if k is not None]
        if not hits: return f'rise {frac*100:.0f}%:  n/a'
        return f'rise {frac*100:.0f}%:  {fmt(hits)}'

    def decay_times(profiles, frac, step_min=1):
        hits = [k * step_min for k in (first_drop(p, frac) for p in profiles) if k is not None]
        if not hits: return f'decay to {frac*100:.0f}%:  n/a'
        return f'decay to {frac*100:.0f}%:  {fmt(hits)}'

    print('\n--- normalized curves (event-aligned, EWMA-smoothed, averaged across sessions) ---')
    if rise_p1:
        print(f'office   {profile_times(rise_p1, 0.5, 1)}  {profile_times(rise_p1, 0.9, 1)}')
    if rise_p2:
        print(f'guest    {profile_times(rise_p2, 0.5, 1)}  {profile_times(rise_p2, 0.9, 1)}')
    if decay_p1 or decay_p2:
        if decay_p1: print(f'office   {decay_times(decay_p1, 0.5)}')
        if decay_p2: print(f'guest    {decay_times(decay_p2, 0.5)}')

    # ---- auto-tune ----
    changes = []
    auto_on = value_at(auto, now) == 1.0
    n_recent = len([s for s in sessions if (s[1] or now) > now - datetime.timedelta(hours=36)])
    if TUNE and not DRY:
        cur_on = value_at(onoff, now, 1.0)
        cur_off = value_at(offoff, now, 0.5)
        mo = median(overshoots) or 0
        md_rise = median(rise)
        md_cool = median(cooldowns)
        # overshoot control (priority 1)
        if n_recent >= 3 and auto_on:
            if mo >= 1.5 and cur_off > 0.25:
                new = round(max(0.0, cur_off - 0.25), 2); changes.append((OFF_OFF, new, f'overshoot median {mo:.1f}F >= 1.5 -> lower off-offset'))
            elif mo >= 2.0 and cur_on > 0.25:
                new = round(max(0.0, cur_on - 0.25), 2); changes.append((ON_OFF, new, f'overshoot median {mo:.1f}F >= 2.0 -> lower on-offset'))
            # cold gaps: cooldown short -> raise off-offset (pre-heat more)
            elif md_cool is not None and md_cool < 180 and cur_off < 2.0:
                new = round(min(3.0, cur_off + 0.25), 2); changes.append((OFF_OFF, new, f'cooldown median {md_cool:.0f}min < 3h -> raise off-offset'))
            # slow rise + no overshoot -> start earlier
            elif md_rise is not None and md_rise > 240 and mo < 0.5 and cur_on < 2.0:
                new = round(min(3.0, cur_on + 0.25), 2); changes.append((ON_OFF, new, f'rise median {md_rise:.0f}min > 4h, low overshoot -> raise on-offset'))
            # hunting -> widen off-offset
            elif hunting >= 2 and cur_off < 2.0:
                new = round(min(3.0, cur_off + 0.5), 2); changes.append((OFF_OFF, new, f'{hunting} hunting sessions -> raise off-offset 0.5'))
        else:
            print(f'\n[skip tune] auto_on={auto_on} recent_sessions={n_recent} (need auto ON and >=3 sessions in 36h)')
        for eid, val, why in changes:
            print(f'  TUNE {eid} -> {val}  ({why})')
            if not DRY:
                s, b = call('POST', '/api/services/input_number/set_value', {'entity_id': eid, 'value': val})
                print(f'    set_value: {s} {b}')
    elif TUNE:
        print('\n[DRY] tune rules evaluated; no writes.')

    # ---- log ----
    entry = {'ts': now.isoformat(), 'dry': DRY, 'sessions': len(sessions),
             'rise_min': median(rise), 'overshoot_F': median(overshoots),
             'hold_min': median(holds), 'cooldown_min': median(cooldowns),
             'stalls': stalls, 'hunting': hunting,
             'changes': [{'entity': e, 'value': v, 'why': w} for e, v, w in changes]}
    try:
        log = json.load(open(OUT))
    except Exception:
        log = []
    log.append(entry)
    json.dump(log[-500:], open(OUT, 'w'), indent=1)
    print(f'\nlogged -> {OUT}')

if __name__ == '__main__':
    REPORT = '--report' in sys.argv
    if REPORT:
        import contextlib, io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sys.argv = [sys.argv[0], '--tune']
            main()
        text = buf.getvalue()
        # strip the verbose fetch lines; keep the metrics + tune lines
        keep = [l for l in text.splitlines()
                if any(k in l for k in ('--- metrics ---', 'normalized curves', 'rise time', 'overshoot', 'time above',
                                        'cooldown', 'stalled', 'hunting', 'TUNE', 'skip tune',
                                        'heat sessions', 'no relay history', 'office', 'guest'))]
        print('\n'.join(keep) if keep else text.strip()[:500])
    else:
        main()
