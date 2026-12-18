/* Playwright mobile-verify harness — copy to /tmp/<name>-test/test.js and adapt.
   Dual-engine: WebKit (real iOS Safari engine) for iPhone, Chromium for Android/desktop.
   Real touch: CDP on Chromium, page.touchscreen on WebKit (no CDP there). */
const { chromium, webkit, devices } = require('playwright');
const path = require('path');

const FILE = 'file://' + path.resolve('/path/to/page.html'); // or http:// for LAN-served
const SHOTS = '/tmp/<name>-test/shots';
let failures = 0;
function check(name, cond, detail) {
  const ok = !!cond;
  if (!ok) failures++;
  console.log((ok ? 'PASS' : 'FAIL') + '  ' + name + (detail ? '  [' + detail + ']' : ''));
}

// Device profiles as data — add a device by adding an entry, not a new test fn.
// engine decides which browser launches it (webkit = iPhone's actual engine).
const DEVICE_PROFILES = {
  iphone: {
    engine: 'webkit', // real iOS Safari engine — validate here, not just Chromium
    ...devices['iPhone 14 Pro'],
    viewport: { width: 393, height: 852 },
    deviceScaleFactor: 3,
    isMobile: true,
    hasTouch: true,
  },
  android: { // no built-in descriptor; hand-built Android Chrome profile
    engine: 'chromium',
    userAgent: 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36',
    viewport: { width: 412, height: 915 },
    deviceScaleFactor: 2.6,
    isMobile: true,
    hasTouch: true,
  },
  desktop: {
    engine: 'chromium',
    userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
    viewport: { width: 1280, height: 800 },
    deviceScaleFactor: 2,
  },
};

// CDP touch on Chromium (no CDP on WebKit — fall back to page.touchscreen).
async function touchTap(page, ctx, x, y, engine) {
  if (engine === 'webkit') { await page.touchscreen.tap(x, y); return; }
  const cdp = await ctx.newCDPSession(page);
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] });
  await page.waitForTimeout(50);
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
}

async function touchDrag(page, ctx, from, to, steps = 6) {
  const cdp = await ctx.newCDPSession(page);
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: from.x, y: from.y }] });
  for (let i = 1; i <= steps; i++) {
    const p = { x: from.x + (to.x - from.x) * (i / steps), y: from.y + (to.y - from.y) * (i / steps) };
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [p] });
    await page.waitForTimeout(30);
  }
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
}

async function setVisibility(page, hidden) {
  await page.evaluate((v) => {
    Object.defineProperty(document, 'hidden', { configurable: true, value: v });
    document.dispatchEvent(new Event('visibilitychange'));
  }, hidden);
}

async function measureFps(page, ms = 3000) {
  return page.evaluate(async (ms) => {
    let n = 0;
    const t0 = performance.now();
    await new Promise((res) => {
      function tick() {
        n++;
        if (performance.now() - t0 < ms) requestAnimationFrame(tick);
        else res();
      }
      requestAnimationFrame(tick);
    });
    return n / ((performance.now() - t0) / 1000);
  }, ms);
}

const browsers = { chromium: null, webkit: null };
async function bootBrowser(engine) {
  if (!browsers[engine]) {
    browsers[engine] = await (engine === 'webkit' ? webkit : chromium).launch();
  }
  return browsers[engine];
}

async function bootTest(engine, name, profile) {
  console.log('\n=== ' + name + ' [' + engine + '] ===');
  const browser = await bootBrowser(engine);
  const ctx = await browser.newContext(profile);
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });

  await page.goto(FILE, { waitUntil: 'load' });
  await page.waitForTimeout(500);

  check(name + ' no JS errors after boot', errors.length === 0, errors.join('; '));
  const fps = await measureFps(page);
  check(name + ' FPS >= 30', fps >= 30, fps.toFixed(1) + ' fps');

  // TODO: interactions — replace with app-specific assertions.
  //   Mobile tap:  const box = await page.locator('#target').boundingBox();
  //                await touchTap(page, ctx, box.x + box.width/2, box.y + box.height/2, engine);
  //   State:       await page.evaluate(() => window.App.state);
  //   Pause:       await setVisibility(page, true);  await page.waitForTimeout(200);
  //                check(name + ' paused in background', await page.evaluate(() => window.App.paused));
  //   Resume:      await setVisibility(page, false);
  //   Functional:  drive the actor toward a target entity, then assert the
  //                consequence (score/progress changed) — never just
  //                "wait N seconds and hope".
  //   Transient UI (popups/particles <2s): screenshot immediately when a polled
  //                counter changes, or force the state via page.evaluate first.

  await page.screenshot({ path: SHOTS + '/' + name + '.png' }); // then vision_analyze it
  await ctx.close();
}

(async () => {
  for (const [name, profile] of Object.entries(DEVICE_PROFILES)) {
    await bootTest(profile.engine, name, profile);
  }
  for (const b of Object.values(browsers)) { if (b) await b.close(); }
  console.log('\n' + (failures ? failures + ' FAILURE(S)' : 'ALL CHECKS PASSED'));
  process.exit(failures ? 1 : 0);
})().catch(e => { console.error('HARNESS ERROR:', e); process.exit(2); });
