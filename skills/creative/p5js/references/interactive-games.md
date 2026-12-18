# Interactive Games in p5.js

Browser games are sketches with a state machine and consequences. Same file structure as any sketch — one self-contained HTML — but the loop must be time-based, entities must be bounded, and feedback must be felt.

## Loop and physics

- Clamp delta time: `dt = min((now - last) / 1000, 0.05)`. Unclamped dt after a tab switch teleports every entity through the catch zone.
- All motion in units per second: `y += vy * dt`. Frame-count motion (`y += 3`) runs 2x faster on 120 Hz displays and half speed under headless capture.
- Damp with `x = lerp(x, target, 1 - Math.pow(k, dt))`, never `lerp(x, target, 0.2)` — the fixed-factor form is framerate-dependent.
- Difficulty is a 0..1 ramp from elapsed time, not a counter of frames.

## Entities

- Plain objects/classes in flat arrays; filter dead ones each frame. Never splice while iterating.
- Bound every pool: particles, floaters, debris all decay and get filtered. A soak run should show constant array lengths and flat heap.
- Collision against the catcher: test `|x - catcherX| < w/2 + r*0.5` and a y-band, not full AABB — a circle-in-a-mouth test feels fairer.

## State machine

`menu | play | paused | over`. Every screen draws the playfield underneath (frozen) so transitions do not flash the background. Auto-pause on `window.blur` for anything with a timer.

## Juice checklist

A catch must be felt, not just counted:
- screen shake (decaying `shake *= Math.pow(k, dt)`, translate by random offsets)
- full-screen flash on rare/good events, red flash on damage
- 12–25 debris particles per event, plus a floating `+N` that pops with `easeOutElastic`
- a short rising pitch per combo step — audio carries more weight than one more particle

## HUD legibility

HUD text sits over a moving scene. Render a dark offset copy then the light face:

```javascript
fill(0, 150);       text(label, x + 1, y + 1);   // shadow
fill(rgba(PAL.mint)); text(label, x, y);         // face
```

Drawing only the shadow leaves the label invisible — the scene shows through. Scale type off `min(width * 0.085, 74)` so portrait phones do not clip titles.

## Audio without assets

One `AudioContext`, oscillators for blips (frequency slide on catch, square wave on damage), and a short generated noise buffer for impacts. Create/resume the context on the first pointer/key event — a context made at load stays suspended and the game is silent.

## Persistence

`localStorage` may throw on `file://` in some browsers: wrap read and write in try/catch with an in-memory fallback.

## Testing hooks

- `?demo=1` autoplay: aims at the nearest good target, lets headless captures show real play and lets a soak test run unattended.
- Expose state on the globals you already use (`state`, `score`, entity arrays) so `Runtime.evaluate` can assert on it.
- Soak: sample `{t, state, score, entityCounts, heap, fps}` every 5s for ~40s. Flat counts and flat heap = no leak; a growing array is a missing filter.
