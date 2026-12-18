#!/usr/bin/env node
// cdp-shot.js — capture p5/interactive sketches at real wall-clock timestamps.
//
// Why: `chrome --headless --screenshot --virtual-time-budget=N` does not advance
// performance.now() for rAF loops, so millis()/deltaTime stay frozen and animated
// sketches capture as an idle first frame. This drives Chrome over CDP instead.
//
// Usage:
//   node cdp-shot.js <file-or-url> [waitMs,...] [outPrefix] [width] [height] [--eval='js']
//   node cdp-shot.js ./sketch.html 2000,6000,12000 shot
//   node cdp-shot.js 'file:///abs/sketch.html?demo=1' 5000 play 1280 800
//
// Writes <prefix>_<ms>ms.png next to cwd and prints live state + any page exceptions.
// Requires Node >= 22 (global WebSocket, global fetch). No npm deps.

const { spawn } = require('child_process');
const fs = require('fs');

const CHROME = process.env.CHROME_BIN ||
  (process.platform === 'darwin'
    ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
    : '/usr/bin/google-chrome');

const args = process.argv.slice(2);
const evalExpr = (args.find(a => a.startsWith('--eval=')) || '').slice(7);
const pos = args.filter(a => !a.startsWith('--'));
const target = pos[0];
if (!target) { console.error('usage: cdp-shot.js <file-or-url> [waitMs,...] [prefix] [w] [h]'); process.exit(2); }

const url = /^https?:|^file:/.test(target) ? target : 'file://' + require('path').resolve(target);
const waits = (pos[1] || '3000').split(',').map(Number).filter(n => !isNaN(n));
const prefix = pos[2] || 'shot';
const W = +(pos[3] || 1280), H = +(pos[4] || 800);
const PORT = 9300 + Math.floor(Math.random() * 400);

const proc = spawn(CHROME, [
  '--headless=new', `--remote-debugging-port=${PORT}`, '--no-first-run', '--no-default-browser-check',
  '--disable-gpu', '--hide-scrollbars', '--mute-audio', `--window-size=${W},${H}`,
  `--user-data-dir=/tmp/cdp-shot-${Date.now()}`, 'about:blank'
], { stdio: 'ignore' });

const sleep = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  let up = false;
  for (let i = 0; i < 80; i++) {
    try { await (await fetch(`http://127.0.0.1:${PORT}/json/version`)).json(); up = true; break; }
    catch (e) { await sleep(150); }
  }
  if (!up) { console.error('CDP did not come up'); proc.kill(); process.exit(1); }

  const t = await (await fetch(`http://127.0.0.1:${PORT}/json/new?about:blank`, { method: 'PUT' })).json();
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  let id = 0; const pend = new Map(); const errors = [];

  ws.addEventListener('message', ev => {
    const m = JSON.parse(ev.data);
    if (m.id && pend.has(m.id)) { pend.get(m.id)(m.result); pend.delete(m.id); }
    if (m.method === 'Runtime.exceptionThrown') {
      const d = m.params.exceptionDetails;
      errors.push((d.exception && d.exception.description) || d.text);
    }
    if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') {
      errors.push('console: ' + m.params.args.map(a => a.value || a.description).join(' '));
    }
  });

  const send = (method, params = {}) => new Promise(res => {
    const i = ++id; pend.set(i, res); ws.send(JSON.stringify({ id: i, method, params }));
  });

  await new Promise(r => ws.addEventListener('open', r));
  await send('Runtime.enable');
  await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 2, mobile: W < 600 });
  await send('Page.navigate', { url });

  let last = 0;
  for (const w of waits) {
    await sleep(Math.max(0, w - last)); last = w;
    if (evalExpr) {
      const r = await send('Runtime.evaluate', { expression: evalExpr, returnByValue: true });
      if (r.exceptionDetails) errors.push('eval: ' + r.exceptionDetails.text);
    }
    const shot = await send('Page.captureScreenshot', { format: 'png' });
    fs.writeFileSync(`${prefix}_${w}ms.png`, Buffer.from(shot.data, 'base64'));
    const st = await send('Runtime.evaluate', {
      expression: `JSON.stringify({state:(typeof state!=='undefined'?state:undefined),score:(typeof score!=='undefined'?score:undefined),t:(typeof t!=='undefined'?+t.toFixed(1):undefined),fps:(typeof frameRate==='function'?Math.round(frameRate()):undefined)})`,
      returnByValue: true
    });
    console.log(`@${w}ms ${st.result.value}`);
  }

  console.log('ERRORS:', errors.length ? JSON.stringify(errors.slice(0, 8), null, 1) : 'none');
  ws.close(); proc.kill();
  process.exit(errors.length ? 1 : 0);
})().catch(e => { console.error('harness failed', e); proc.kill(); process.exit(1); });
