#!/usr/bin/env python3
"""Headless-Chromium JSON fetch — Cloudflare-challenge fallback.

Used by stream_ultra_watcher.py when plain curl gets a bot-challenge page
(403 + "Verifying your connection") instead of the Shopify JSON endpoint.
The headless browser shell passes the JS challenge; plain curl does not.

Usage: python3 headless_json_fetch.py <url> [<url> ...]
Prints one line per URL:  <url>\t<tab-sep-json-or-EMPTY>
The json field is the raw response body text, or "EMPTY" when the body
was empty (e.g. a real 404 page). Caller parses/validates.
"""
import asyncio, os, sys

EXEC = os.path.expanduser(
    "~/Library/Caches/ms-playwright/chromium_headless_shell-1234/"
    "chrome-headless-shell-mac-arm64/chrome-headless-shell")
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15")


async def fetch(url):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=EXEC, headless=True,
            args=["--no-sandbox",
                  "--disable-blink-features=AutomationControlled"])
        ctx = await b.new_context(user_agent=UA,
            viewport={"width": 1440, "height": 900})
        p = await ctx.new_page()
        try:
            await p.goto(url, wait_until="domcontentloaded", timeout=45000)
            await p.wait_for_timeout(1500)
            body = await p.evaluate(
                "document.body ? document.body.innerText : ''")
        finally:
            await b.close()
        return body or ""


async def main(urls):
    results = []
    for u in urls:
        try:
            body = await fetch(u)
            results.append((u, body.strip() or "EMPTY"))
        except Exception as e:
            results.append((u, "ERR:" + type(e).__name__))
    for u, b in results:
        # tab-escape the body so one line per URL stays parseable
        print(u + "\t" + b.replace("\t", " ").replace("\n", " "))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
