#!/usr/bin/env python3
"""Headless-Chromium fetch of a page that WAITS for JS-rendered content.

Used by iphone17pm_watcher.py when plain curl gets Amazon's soft-wall
(bm-verify redirect stub instead of the search grid). The headless shell
executes the bot-check JS and lands on the real page; we then wait (up to
~36s) for the results grid to render before dumping the DOM.

Usage: python3 amz_headless_wait.py <url>
Prints the raw HTML body to stdout (empty on any failure). Always exits 0.
"""
import asyncio, os, sys

EXEC = os.path.expanduser(
    "~/Library/Caches/ms-playwright/chromium_headless_shell-1234/"
    "chrome-headless-shell-mac-arm64/chrome-headless-shell")
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15")

# Wait until one of these markers appears in the DOM (Amazon search grid).
READY_MARKERS = ('data-asin="', "a-price")


async def main(url):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=EXEC, headless=True,
            args=["--no-sandbox",
                  "--disable-blink-features=AutomationControlled"])
        try:
            ctx = await b.new_context(user_agent=UA,
                viewport={"width": 1440, "height": 1000})
            p = await ctx.new_page()
            await p.goto(url, wait_until="domcontentloaded", timeout=60000)
            body = ""
            for _ in range(12):
                await p.wait_for_timeout(3000)
                body = await p.content()
                if any(m in body for m in READY_MARKERS):
                    break
            sys.stdout.write(body)
        finally:
            await b.close()


if __name__ == "__main__":
    try:
        asyncio.run(main(sys.argv[1]))
    except Exception:
        pass
    sys.exit(0)
