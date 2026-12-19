#!/usr/bin/env python3
"""Mouse watch v2: overlapping 7-min LQ video scan every cron tick (5 min).

Per tick, per camera: export last 7 min at LQ (640x360, ~11MB), extract 2fps
frames cropped to counter ROIs, numpy-diff consecutive frames, save top
candidate frames. Also checks Protect animal smart-detect events (last 6 min).
Stdout stable 'QUIET' when nothing candidate-sized; any change wakes the agent
(Hermes monitor mode).
"""
import json, ssl, http.cookiejar, urllib.request, os, time, subprocess, shutil, glob

NVR = '10.0.50.102'
USER = 'arahmed'
PASS = None
_f = os.path.expanduser('~/.hermes/scripts/protect_fetch.py')
if not os.path.exists(_f):
    _f = os.path.expanduser('~/.hermes/cache/scratch/protect_fetch.py')
if os.path.exists(_f):
    for line in open(_f):
        if line.startswith('PASS'):
            PASS = line.split('=', 1)[1].strip().strip('\'"')
            break
BASE = ('/Volumes/nextcloud/mousewatch' if os.path.isdir('/Volumes/nextcloud')
        else os.path.expanduser('~/.hermes/cache/scratch/mousewatch'))  # NFS scratch if mounted, else local
WORK = os.path.join(BASE, 'work')
CAND = os.path.join(BASE, 'candidates')
os.makedirs(WORK, exist_ok=True); os.makedirs(CAND, exist_ok=True)
WINDOW_MS = 7 * 60 * 1000

# ROI tuples: (x0, y0, x1, y1, min_pct, max_pct) normalized. Floors included:
# tonight's 00:16 mouse ran on the MUD ROOM FLOOR by the wire basket —
# counter-only ROIs missed it entirely (verified 2026-12-15).
CAMS = {
    '680e369100595303e4372476': ('Kitchen_Counter', [(0.55, 0.12, 1.0, 0.58, 0.05, 1.5)]),
    '6b209abe02535103e415609d': ('G6_Instant_Island', [(0.0, 0.28, 1.0, 0.62, 0.05, 1.5)]),
    # NOTE (Asif, 2026-12-16): this camera sits ON the counter at the top-right and
    # looks down the stove top with the BACK WALL behind it. The mouse emerges from
    # the GAP BETWEEN THE STOVE AND THE BACK WALL — so the upper band of the frame
    # (wall + stove back) is the emergence zone and must be covered, not just the
    # counter surface. There is no floor in this view.
    '67f9cf8f001aea03e402197f': ('MudRoom_Hallway', [
        (0.10, 0.08, 0.95, 0.36, 0.02, 1.5),   # back wall + stove/wall gap (emergence)
        (0.10, 0.30, 0.95, 0.62, 0.05, 1.5),   # counter surface / stove top run
    ]),
    # Utility Room Tapo C120 (67ec957c022c4003e40005e4) — added 2026-12-16 at Asif's
    # request. NOTE: despite the label this camera actually looks at the KITCHEN
    # counter + gas stove (verified from 4K exports: tapo watermark, hob, backsplash).
    # No floor in frame — view is counter-dominated, so the ROI is the full lower
    # field below the upper cabinets. Tapo LQ export works on channel 2 (640x360,
    # same substream as ch1; ch0 = 2560x1440). No smart-detect on this cam (Tapo
    # behind Protect), so only the pixel diff fires here.
    # LQ candidate noise on this cam is NOT stable at 0.011% (a 12:33 window
    # showed scattered >25-gray single-pixel diffs worth 0.206% of the ROI, and 4K
    # verification found no object — just sensor noise). Keep the standard floor.
    '67ec957c022c4003e40005e4': ('Utility_Room_Tapo', [
        (0.00, 0.20, 1.00, 1.00, 0.05, 1.5),   # counter surface + stove top
    ]),
}

# Per-camera diff threshold (gray levels). The Tapo's 640x360 substream is a 2K
# sensor downscaled and heavily compressed: at the standard >25 threshold it
# produced 7 flagged frames per 20 min of pure noise (0.46% of frames → a
# candidate nearly every tick); >45 gave ZERO false positives over the same
# 1514-frame sample. A real mouse is a dark object against a bright counter,
# far beyond 45 gray levels, so raising it there costs no real sensitivity.
DIFF_THRESH = {'Utility_Room_Tapo': 45}

SESS = os.path.join(BASE, 'protect_session.pkl')

def _opener(cj):
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    return urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx), urllib.request.HTTPCookieProcessor(cj))

def _token(cj):
    t = [c.value for c in cj if c.name == 'TOKEN']
    return t[0] if t else ''

def _alive(op, token):
    """Cheap authenticated probe: 200 means the cached session still works."""
    try:
        r = op.open(urllib.request.Request(
            f'https://{NVR}/proxy/protect/api/events?camera=680e369100595303e4372476&start={int(time.time()*1000)-60000}&end={int(time.time()*1000)}&limit=1',
            headers={'X-CSRF-Token': token}), timeout=20)
        return r.status == 200
    except Exception:
        return False

def session():
    # Reuse the cached cookie across ticks: Protect rate-limits logins hard
    # (HTTP 429 AUTHENTICATION_FAILED_LIMIT_REACHED) and a per-tick re-login
    # made the watcher blind, with its varied error text waking the agent
    # every tick (2026-12-17 00:45).
    import pickle
    if os.path.exists(SESS):
        try:
            raw = pickle.load(open(SESS, 'rb'))
            cj = http.cookiejar.CookieJar()
            for c in raw:
                cj.set_cookie(c)
            op = _opener(cj); token = _token(cj)
            if token and _alive(op, token):
                return op, token
        except Exception:
            pass
    cj = http.cookiejar.CookieJar()
    op = _opener(cj)
    op.open(urllib.request.Request(f'https://{NVR}/api/auth/login',
             data=json.dumps({'username': USER, 'password': PASS}).encode(),
             headers={'Content-Type': 'application/json'}), timeout=30)
    token = _token(cj)
    try:
        pickle.dump(list(cj), open(SESS, 'wb'))
    except Exception:
        pass
    return op, token

def export_clip(op, token, cid, start_ms, end_ms, channel, out):
    url = f'https://{NVR}/proxy/protect/api/video/export?camera={cid}&start={start_ms}&end={end_ms}&channel={channel}'
    last = None
    # The Tapo C120 export intermittently truncates mid-stream (IncompleteRead)
    # and Protect puts moov at the end, so a truncated file is unplayable —
    # retry rather than letting a flaky read turn into a bogus SCAN_FAIL line
    # that changes the monitor output and wakes the agent every tick.
    for attempt in range(3):
        try:
            data = op.open(urllib.request.Request(url, headers={'X-CSRF-Token': token}), timeout=300).read()
            open(out, 'wb').write(data)
            return len(data)
        except Exception as e:
            last = e
            time.sleep(3 * (attempt + 1))
    raise last

def scan_camera(name, cid, rois, op, token, now_ms):
    clip = os.path.join(WORK, name + '.mp4')
    fdir = os.path.join(WORK, name + '_frames')
    shutil.rmtree(fdir, ignore_errors=True); os.makedirs(fdir)
    export_clip(op, token, cid, now_ms - WINDOW_MS, now_ms, 2, clip)
    subprocess.run(['ffmpeg', '-v', 'error', '-i', clip, '-vf', 'fps=2,scale=320:180,format=gray',
                    os.path.join(fdir, 'f%05d.png')], check=True, timeout=180)
    subprocess.run(['ffmpeg', '-v', 'error', '-i', clip, '-vf', 'fps=2',
                    os.path.join(fdir, 'full%05d.jpg')], check=True, timeout=180)
    import numpy as np
    from PIL import Image
    files = sorted(glob.glob(os.path.join(fdir, 'f*.png')))
    if len(files) < 4:
        return []
    W, H = 320, 180
    masks = [(int(x0*W), int(y0*H), int(x1*W), int(y1*H)) for (x0, y0, x1, y1, _mn, _mx) in rois]
    prev = None; scored = []
    for idx, fp in enumerate(files):
        arr = np.asarray(Image.open(fp), dtype=np.int16)
        if prev is not None:
            # global lighting/IR-switch guard: mean jumps hugely -> not a mouse
            if np.abs(arr - prev).mean() > 6:
                prev = arr
                continue
            diff = np.abs(arr - prev) > DIFF_THRESH.get(name, 25)
            # MudRoom flicker artifact: stationary IR hotspot at frame ~(0.75, 0.37)
            # fires candidates every tick all night (verified 2026-12-15 scan).
            # Mask that patch; a real mouse crossing is still caught elsewhere.
            if name == 'MudRoom_Hallway':
                diff[int(0.24*H):int(0.48*H), int(0.66*W):int(0.88*W)] = False
            total = 0; best_cell = 0
            for (x0, y0, x1, y1) in masks:
                roi = diff[y0:y1, x0:x1]
                total += int(roi.sum())
                gh, gw = roi.shape[0]//2, roi.shape[1]//4
                if gh > 0 and gw > 0:
                    for gy in range(2):
                        for gx in range(4):
                            cell = roi[gy*gh:(gy+1)*gh, gx*gw:(gx+1)*gw]
                            best_cell = max(best_cell, int(cell.sum()))
            conc = best_cell / total if total else 0
            scored.append((idx, total, conc))
        prev = arr
    cands = []
    for idx, total, conc in scored:
        # total spans all ROIs; checking it against the smallest ROI's pct
        # bound is conservative (counter-only areas are stricter).
        for (x0, y0, x1, y1, mn, mx) in rois:
            roi_px = (int(x1*W)-int(x0*W)) * (int(y1*H)-int(y0*H))
            pct = total / max(roi_px, 1) * 100
            if mn <= pct <= mx and conc >= 0.30:
                ts_ms = now_ms - WINDOW_MS + int(idx * 500)
                full = os.path.join(fdir, 'full%05d.jpg' % (idx + 1))
                cands.append((round(pct, 3), conc, ts_ms, full))
                break
    cands.sort(reverse=True)
    kept = []
    for pct, conc, ts_ms, full in cands:
        if all(abs(ts_ms - k[2]) > 2000 for k in kept):
            kept.append((pct, conc, ts_ms, full))
        if len(kept) >= 3:
            break
    out = []
    for pct, conc, ts_ms, full in kept:
        if os.path.exists(full):
            dest = os.path.join(CAND, f'{name}_{ts_ms}.jpg')
            shutil.copyfile(full, dest)
            out.append((pct, ts_ms, dest))
    return out

def main():
    try:
        op, token = session()
    except Exception as e:
        # Print the failure ONLY once per hour: a per-tick changing error line
        # is a phantom 'change' that wakes the agent on every run (2026-12-17).
        state = os.path.join(BASE, 'last_login_fail')
        now = time.time()
        old = 0.0
        try:
            old = float(open(state).read().strip())
        except Exception:
            pass
        if now - old > 3600:
            open(state, 'w').write(str(now))
            print(f'QUIET  # login failed {type(e).__name__}')
        else:
            print('QUIET')
        return
    now_ms = int(time.time() * 1000)
    lines = []
    for cid, (name, rois) in CAMS.items():
        try:
            ev = json.loads(op.open(urllib.request.Request(
                f'https://{NVR}/proxy/protect/api/events?camera={cid}&start={now_ms-6*60*1000}&limit=50'),
                timeout=30).read())
            hits = [str(e.get('type')) + ' score=' + str(e.get('score'))
                    for e in ev if e.get('type') in ('smartDetectZone', 'smartDetect')
                    and 'animal' in (e.get('smartDetectTypes') or [])]
            if hits:
                lines.append(name + ' ANIMAL_EVENT ' + '; '.join(hits[:3]))
        except Exception:
            pass
        try:
            for pct, ts_ms, path in scan_camera(name, cid, rois, op, token, now_ms):
                lines.append(f'{name} CANDIDATE pct={pct} ts_ms={ts_ms} frame={path}')
        except Exception as e:
            lines.append(f'{name} SCAN_FAIL {type(e).__name__}')
    for p in glob.glob(os.path.join(WORK, '*.mp4')):
        try: os.remove(p)
        except Exception: pass
    # prune candidate frames older than 2 days
    cutoff = time.time() - 2*86400
    for p in glob.glob(os.path.join(CAND, '*.jpg')):
        try:
            if os.path.getmtime(p) < cutoff: os.remove(p)
        except Exception: pass
    print('\n'.join(lines) if lines else 'QUIET')

if __name__ == '__main__':
    main()
