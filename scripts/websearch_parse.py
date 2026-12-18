#!/usr/bin/env python3
"""Parser for websearch.sh. Usage: websearch_parse.py <bing-html-file> <n>"""
import re, sys, html

def main():
    if len(sys.argv) < 3:
        print("usage: websearch_parse.py <html> <n>", file=sys.stderr)
        return 1
    path, n = sys.argv[1], int(sys.argv[2])
    raw = open(path, encoding="utf-8", errors="replace").read()
    blocks = re.split(r'<li class="b_algo"', raw)[1:]
    count = 0
    for b in blocks:
        m = re.search(r'<h2[^>]*>\s*<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', b, re.S)
        if not m:
            continue
        url = html.unescape(m.group(1))
        mu = re.search(r'u=a1([A-Za-z0-9+/=]+)', url)
        if mu:
            import base64
            padded = mu.group(1) + "=" * ((4 - len(mu.group(1)) % 4) % 4)
            try:
                url = base64.b64decode(padded).decode("utf-8", "replace")
            except Exception:
                pass
        title = html.unescape(re.sub('<[^>]+>', '', m.group(2))).strip()
        if not title:
            continue
        print(f"{count+1}. {title} | {url}")
        s = re.search(r'<p[^>]*>(.*?)</p>', b, re.S)
        if s:
            snippet = html.unescape(re.sub('<[^>]+>', '', s.group(1))).strip()
            if snippet:
                print(f"   {snippet[:200]}")
        count += 1
        if count >= n:
            break
    if count == 0:
        print("NO RESULTS (or endpoint blocked)")
    return 0

if __name__ == "__main__":
    sys.exit(main())
