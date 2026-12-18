#!/usr/bin/env python3
"""Export a Protect video clip. Usage: protect_fetch.py <camera_id> <start_ms> <end_ms> <channel> <out_path>"""
import json, ssl, http.cookiejar, urllib.request, sys
NVR = "10.0.50.102"
USER = "arahmed"
PASS = "R@afay24Iloveus1002"
def session():
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx), urllib.request.HTTPCookieProcessor(cj))
    op.open(urllib.request.Request(f"https://{NVR}/api/auth/login", data=json.dumps({"username": USER, "password": PASS}).encode(), headers={"Content-Type": "application/json"}), timeout=30)
    token = [c.value for c in cj if c.name == "TOKEN"]
    return op, (token[0] if token else "")
if __name__ == "__main__":
    cid, start_ms, end_ms, channel, out = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
    op, token = session()
    url = f"https://{NVR}/proxy/protect/api/video/export?camera={cid}&start={start_ms}&end={end_ms}&channel={channel}"
    data = op.open(urllib.request.Request(url, headers={"X-CSRF-Token": token}), timeout=300).read()
    open(out, "wb").write(data)
    print(f"wrote {len(data)} bytes -> {out}")
