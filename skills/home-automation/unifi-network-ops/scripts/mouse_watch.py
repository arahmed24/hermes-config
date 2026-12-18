#!/usr/bin/env python3
"""Mouse watch v2: overlapping 7-min LQ video scan every cron tick (5 min).

Per tick, per camera: export last 7 min at LQ (640x360, ~11MB), extract 2fps
frames cropped to counter ROIs, numpy-diff consecutive frames, save top
candidate frames. Also checks Protect animal smart-detect events (last 6 min).
Stdout stable 'QUIET' when nothing candidate-sized; any change wakes the agent
(Hermes monitor mode). Install as ~/.hermes/scripts/mouse_watch.py and pass
just the filename to --monitor-script. Credentials: UNIFI_PROTECT_PASS env,
else reuse the PASS line of the existing protect_fetch.py helper. Never echo.
"""
import json, ssl, http.cookiejar, urllib.request, os, time, subprocess, shutil, glob

NVR = os.environ.get('UNIFI_NVR', '10.0.50.102')
USER = os.environ.get('UNIFI_NVR_USER', 'arahmed')
PASS = os.environ.get('UNIFI_PROTECT_PASS')
if not PASS:
    _f = os.path.expanduser('~/.hermes/cache/scratch/protect_fetch.py')
    if os.path.exists(_f):
        for line in open(_f):
            if line.startswith('PASS'):
                PASS = line.split('=', 1)[1].strip().strip(chr(39) + chr(34))
                break
BASE = os.path.expanduser('~/.hermes/cache/scratch/mousewatch')
WORK = os.path.join(BASE, 'work')
CAND = os.path.join(BASE, 'candidates')
os.makedirs(WORK, exist_ok=True); os.makedirs(CAND, exist_ok=True)
WINDOW_MS = 7 * 60 * 1000

# Verify framing/roles live before trusting these names/ROIs; exclude any camera
# whose export path fails (e.g. third-party integrations).
CAMS = {
    '680e369100595303e4372476': ('Kitchen_Counter', [(0.55, 0.12, 1.0, 0.58)]),
    '6b209abe02535103e415609d': ('G6_Instant_Island', [(0.0, 0.28, 1.0, 0.62)]),
    '67f9cf8f001aea03e402197f': ('MudRoom_Hallway', [(0.20, 0.30, 0.80, 0.62)]),
}

def session():
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx), urllib.request.HTTPCookieProcessor(cj))
    op.open(urllib.request.Request(f'https://{NVR}/api/auth/login',
             data=json.dumps({'username': USER, 'password': PASS}).encode(),
             headers={'Content-Type': 'application/json'}), timeout=30)
    token = [c.value for c in cj if c.name == 'TOKEN']
    return op, (token[0] if token else '')

def export_clip(op, token, cid, start_ms, end_ms, channel, out):
    url = f'https://{NVR}/proxy/protect/api/video/export?camera={cid}&start={start_ms}&end={end_ms}&channel={channel}'
    data = op.open(urllib.request.Request(url, headers={'X-CSRF-Token': token}), timeout=300).read()
    open(out, 'wb').write(data)
    return len(data)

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
    masks = [(int(x0*W), int(y0*H), int(x1*W), int(y1*H)) for (x0, y0, x1, y1) in rois]
    prev = None; scored = []
    for idx, fp in enumerate(files):
        arr = np.asarray(Image.open(fp), dtype=np.int16)
        if prev is not None:
            # global lighting/IR-switch guard: mean jumps hugely -> not a mouse
            if np.abs(arr - prev).mean() > 6:
                prev = arr
                continue
            diff = np.abs(arr - prev) > 25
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
            roi_px = sum((x1-x0)*(y1-y0) for (x0, y0, x1, y1) in masks)
            pct = total / max(roi_px, 1) * 100
            conc = best_cell / total if total else 0
            scored.append((pct, conc, idx))
        prev = arr
    cands = []
    for pct, conc, idx in scored:
        # mouse-sized: >0.05% of ROI changed, <1.5% (people usually bigger), concentrated
        if 0.05 <= pct <= 1.5 and conc >= 0.30:
            ts_ms = now_ms - WINDOW_MS + int(idx * 500)
            full = os.path.join(fdir, 'full%05d.jpg' % (idx + 1))
            cands.append((round(pct, 3), conc, ts_ms, full))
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
        print('QUIET  # login failed ' + type(e).__name__)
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
