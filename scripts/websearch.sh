#!/usr/bin/env bash
# websearch.sh <query> [n] — keyless web search via Bing (no API key needed).
# Prints up to N (default 6) results as "1. title | url" plus a snippet line each.
set -euo pipefail
# Prefer the Hermes venv python3: /usr/bin/python3 is blocked by the Xcode
# license prompt (rc=69), and /opt/homebrew/bin/python3 gets Permission denied
# from the sandboxed terminal (2026-09-15 cron failure).
export PATH="/Users/openclaw/.hermes/hermes-agent/venv/bin:$PATH"
Q="${1:?usage: websearch.sh <query> [n]}"
N="${2:-6}"
UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36'
TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT
if ! curl -sL --max-time 20 -A "$UA" -H 'Accept-Language: en-US,en;q=0.9' \
  "https://www.bing.com/search?q=$(python3 -c 'import urllib.parse,sys;print(urllib.parse.quote(sys.argv[1]))' "$Q")&count=15" -o "$TMP"; then
  echo "SEARCH FAILED (network)" >&2
  exit 1
fi
python3 - "$TMP" "$N" << 'PYEOF'
import re, sys, html
path, n = sys.argv[1], int(sys.argv[2])
raw = open(path, encoding="utf-8", errors="replace").read()
blocks = re.split(r'<li class="b_algo"', raw)[1:]
count = 0
for b in blocks:
    m = re.search(r'<h2[^>]*>\s*<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', b, re.S)
    if not m:
        continue
    url = html.unescape(m.group(1))
    # Bing wraps results in redirect links: u=a1<base64 of real URL>
    import base64
    mu = re.search(r'u=a1([A-Za-z0-9+/=]+)', url)
    if mu:
        try:
            url = base64.b64decode(mu.group(1) + "==="[: (4 - len(mu.group(1)) % 4) % 4]).decode("utf-8", "replace")
        except Exception:
            pass
    title = html.unescape(re.sub(r'<[^>]+>', '', m.group(2))).strip()
    if not title:
        continue
    print(f"{count+1}. {title} | {url}")
    s = re.search(r'<p[^>]*>(.*?)</p>', b, re.S)
    if s:
        snippet = html.unescape(re.sub(r'<[^>]+>', '', s.group(1))).strip()
        if snippet:
            print(f"   {snippet[:200]}")
    count += 1
    if count >= n:
        break
if count == 0:
    print("NO RESULTS (or endpoint blocked)")
PYEOF
