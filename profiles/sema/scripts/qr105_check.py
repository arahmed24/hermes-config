#!/usr/bin/python3
"""QR105 monitor (Doha -> London Heathrow T4). MONITOR-SCRIPT mode.
Output MUST be hash-stable: no timestamps, no live countdowns.
Only genuine state changes (times, status class) alter the output,
which is what wakes the agent.
"""
from playwright.sync_api import sync_playwright
import re, sys, json

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
PROFILE = "/tmp/fa-profile"
URL = "https://www.flightaware.com/live/flight/QTR105"
BASELINE = {"dep": "01:10", "arr": "06:25"}  # scheduled times (14 Sep check)

p = sync_playwright().start()
try:
    ctx = p.chromium.launch_persistent_context(
        PROFILE,
        executable_path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        headless=True,
        args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
        user_agent=UA,
        locale="en-GB",
        viewport={"width": 1440, "height": 900},
    )
    page = ctx.pages[0]
    page.goto(URL, wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(6000)
    body = page.inner_text("body")
    ctx.close()
except Exception as e:
    print("ERROR:", str(e)[:200])
    sys.exit(0)
finally:
    p.stop()

lines = [l.replace("\xa0", " ").strip() for l in body.splitlines()]

# --- Normalized status class (countdown stripped) ---
st = None
m = re.search(r"(EXPECTED TO DEPART|IN FLIGHT|ARRIVED|CANCELLED|DELAYED|DIVERTED|SCHEDULED)[^\n]*", body)
if m:
    st = m.group(1)
# IN FLIGHT often includes "OVER ...": keep only the class word, drop volatile parts
st = st

# --- Upcoming Flights table times ---
def grab(block_start):
    try:
        i = next(k for k, l in enumerate(lines) if l == block_start)
    except StopIteration:
        return []
    end = len(lines)
    for k in range(i + 1, min(i + 60, len(lines))):
        if lines[k] in ("Past Flights", "Not your flight?"):
            end = k
            break
    return lines[i + 1:end]

times = re.compile(r"^\d{1,2}:\d{2}")
up = grab("Upcoming Flights")
dep_t = arr_t = None
for l in up:
    if times.match(l):
        if dep_t is None:
            dep_t = l.split()[0]
        elif arr_t is None:
            arr_t = l.split()[0]
            break

# --- Arrived detail (stable once landed: date + actual time) ---
arrived = None
if st == "ARRIVED":
    m = re.search(r"landed at ([^|\n]+)", body)
    if m:
        arrived = re.sub(r"\s+", " ", m.group(1)).strip()

flags = []
if st in ("CANCELLED", "DIVERTED"):
    flags.append(f"ALERT: flight {st}")
if st == "DELAYED":
    flags.append("ALERT: flight delayed")
if dep_t and dep_t != BASELINE["dep"]:
    flags.append(f"departure time changed: {BASELINE['dep']} -> {dep_t}")
if arr_t and arr_t != BASELINE["arr"]:
    flags.append(f"arrival time changed: {BASELINE['arr']} -> {arr_t} (Heathrow, local)")

out = {
    "status": st,
    "dep": dep_t,
    "arr": arr_t,
    "arrived": arrived,
    "flags": flags,
}
print(json.dumps(out, sort_keys=True, indent=1))
