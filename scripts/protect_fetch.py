#!/usr/bin/env python3
"""Export a Protect video clip. Usage: protect_fetch.py <camera_id> <start_ms> <end_ms> <channel> <out_path>"""
import json, ssl, http.cookiejar, urllib.request, sys, os, time, pickle
NVR = "10.0.50.102"
USER = "arahmed"
PASS = "R@afay24Iloveus1002"
SESS = os.path.expanduser("~/.hermes/cache/scratch/mousewatch/protect_session.pkl")


def _ctx():
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    return ctx


def _opener(cj):
    return urllib.request.build_opener(urllib.request.HTTPSHandler(context=_ctx()),
                                       urllib.request.HTTPCookieProcessor(cj))


def _token(cj):
    t = [c.value for c in cj if c.name == "TOKEN"]
    return t[0] if t else ""


def _alive(op, token):
    try:
        r = op.open(urllib.request.Request(
            f"https://{NVR}/proxy/protect/api/events?camera=680e369100595303e4372476"
            f"&start={int(time.time()*1000)-60000}&end={int(time.time()*1000)}&limit=1",
            headers={"X-CSRF-Token": token}), timeout=20)
        return r.status == 200
    except Exception:
        return False


def session():
    """Reuse a cached Protect cookie; only log in when it is missing or dead.

    Protect rate-limits /api/auth/login hard (HTTP 403 then 429
    AUTHENTICATION_FAILED_LIMIT_REACHED, renewed by every retry). A fresh login
    per helper call kept the account locked out and 403'd every camera export,
    which surfaced as `SCAN_FAIL HTTPError` on all cameras at once and blinded
    the watcher (2026-12-18 20:10). A reused cookie is never throttled.
    """
    if os.path.exists(SESS):
        try:
            raw = pickle.load(open(SESS, "rb"))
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
    op.open(urllib.request.Request(f"https://{NVR}/api/auth/login",
             data=json.dumps({"username": USER, "password": PASS}).encode(),
             headers={"Content-Type": "application/json"}), timeout=30)
    token = _token(cj)
    try:
        os.makedirs(os.path.dirname(SESS), exist_ok=True)
        pickle.dump(list(cj), open(SESS, "wb"))
    except Exception:
        pass
    return op, token


if __name__ == "__main__":
    cid, start_ms, end_ms, channel, out = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
    op, token = session()
    url = f"https://{NVR}/proxy/protect/api/video/export?camera={cid}&start={start_ms}&end={end_ms}&channel={channel}"
    data = op.open(urllib.request.Request(url, headers={"X-CSRF-Token": token}), timeout=300).read()
    open(out, "wb").write(data)
    print(f"wrote {len(data)} bytes -> {out}")
