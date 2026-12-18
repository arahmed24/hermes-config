# NEON DRIFT Game Build Workflow

NEON DRIFT is a single-file HTML5 canvas game deployed via medusa container (geteven.tranquillo.casa). This guide covers the build, deploy, and verification workflow.

## Architecture

- **Single-file HTML build**: All JavaScript, CSS, and assets (including base64-encoded images/audio) are inline in one `.html` file
- **Container deployment**: nginx serves the file from a bind mount at `/mnt/dockerdata/stacks/neon-drift/www/`
- **No build step**: Pure vanilla JS + Canvas 2D API + Web Audio — no frameworks, no external dependencies
- **Contract**: `window.Game` API, 900×600 logical canvas, event bus (`fire/hit/playerHit/powerup/wave/gameover/start`)

## Version History

- **v5**: Baseline with baked ElevenLabs Urdu voice clips (hit/kill/player), chappal bullets, friend's couture photos as enemy sprites
- **v6-enhanced**: Added nebula clouds, star glow/sparkles, 3-layer engine flames, gradient ship body, bullet trails, particle motion blur

## Build Procedure

### 1. Identify the source structure

The game lives in `~/.openclaw/workspace/games/neon-drift/`:
- `neon-drift-v5.html` — current live build (single-file, ~600K)
- `core.js`, `gameplay.js`, `render.js`, `audio.js` — modular source (not used in production)
- `sprites/` — enemy photo assets (base64-encoded in v5)
- `CONTRACT.md` — API contract and module ownership

### 2. Patch the single-file build directly

**Do NOT rebuild from modular sources** — the production build is the single-file HTML. Edit it directly:

```bash
# Copy current live build
cp neon-drift-v5.html neon-drift-v6-final.html

# Locate functions to patch
grep -n "function drawPlayer\|function drawBullets\|function drawBackground" neon-drift-v6-final.html

# Use patch tool with exact function signatures
# Example: patch drawBackground to add nebula clouds
```

**Critical**: Preserve all inline base64 assets (voice clips, sprite images). Edit only JavaScript functions, never the data arrays.

**NEVER deploy a concatenation of modular source files** (`cat index.html core.js gameplay.js render.js audio.js > build.html`). The modular `.js` files do NOT contain the inline base64 assets — they live only in the single-file production build. A module concatenation will be ~58K vs the production ~600K, and will silently drop all sprites, voice clips, and other baked assets. The result will load without errors but render blank/broken visuals. Always patch the single-file build in place.

### 3. Syntax-check the build

Extract the `<script>` body and validate:

```bash
# Extract JS between <script> tags (lines 51-1355 in v5)
sed -n '51,1355p' neon-drift-v6-final.html > /tmp/check-enhanced.js

# Syntax check
node -c /tmp/check-enhanced.js && echo "✓ Syntax OK"
```

### 4. Deploy to medusa

```bash
# Copy to medusa
scp -i ~/.ssh/medusa_key neon-drift-v6-final.html root@10.0.50.120:/tmp/

# Deploy to container bind mount
ssh -i ~/.ssh/medusa_key root@10.0.50.120 "\
  cp /tmp/neon-drift-v6-final.html /mnt/dockerdata/stacks/neon-drift/www/index.html && \
  echo 'v6-enhanced' > /mnt/dockerdata/stacks/neon-drift/www/ver.txt
"
```

**Backup before deploy** (standing gate):
```bash
ssh -i ~/.ssh/medusa_key root@10.0.50.120 "\
  cp /mnt/dockerdata/stacks/neon-drift/www/index.html \
     /mnt/dockerdata/stacks/neon-drift/www/index.html.backup-$(date +%Y%m%d)
"
```

### 5. Verify deployment

```bash
# Check served file changed
curl -s http://10.0.50.120:8080/ | head -20

# Visual verification via headless Chrome
node cdp_states.js "http://10.0.50.120:8080/" 1280 800 v6final '[
  {"name":"load","wait":2500},
  {"name":"menu","wait":1500}
]'

# Analyze screenshot
vision_analyze image_url=... question="Describe the visual quality..."
```

### 6. Rollback procedure (if deployment breaks the game)

If the deployed build is broken (missing sprites, blank canvas, JS errors), restore the backup immediately:

```bash
# Restore from the bind-mount backup
ssh -i ~/.ssh/medusa_key root@10.0.50.120 "\
  cp /mnt/dockerdata/stacks/neon-drift/www/index.html.backup-$(date +%Y%m%d) \
     /mnt/dockerdata/stacks/neon-drift/www/index.html && \
  echo 'v5' > /mnt/dockerdata/stacks/neon-drift/www/ver.txt
"

# Verify restoration
curl -s http://10.0.50.120:8080/ | wc -c  # Should be ~600K, not ~58K
```

**Rollback is not failure** — it's the safety net working as designed. The user's standing gate ("save a copy before you touch anything") exists precisely so a broken deploy is recoverable in seconds. Restore first, diagnose second.

## Graphics Enhancement Techniques

### Nebula clouds (animated background)
```javascript
// Add to drawBackground()
var time = Date.now() * 0.0001;
c.save();
c.globalAlpha = 0.04;
c.globalCompositeOperation = 'lighter';

for (var i = 0; i < 3; i++) {
  var nx = (W * 0.3 + Math.sin(time + i * 2.1) * W * 0.25) % W;
  var ny = (H * 0.4 + Math.cos(time * 0.7 + i * 1.7) * H * 0.3) % H;
  var nr = Math.max(W, H) * (0.25 + i * 0.08);
  var neb = c.createRadialGradient(nx, ny, 0, nx, ny, nr);
  // Color stops for purple/pink/blue
  c.fillStyle = neb;
  c.fillRect(0, 0, W, H);
}
c.restore();
```

### Multi-layered engine flames
```javascript
// 3 layers: outer red-orange, middle orange, inner yellow-white
var flick = 0.7 + 0.3 * Math.sin(t*40 + x*0.1);
c.globalCompositeOperation = 'lighter';

// Outer flame
glow(c, '#ff6b35', 20);
c.fillStyle = 'rgba(255,107,53,' + (0.4*flick) + ')';
// ... draw triangle

// Middle flame
glow(c, '#ff9a3c', 14);
// ... draw triangle

// Inner core
glow(c, '#ffe9a8', 10);
// ... draw triangle
```

### Bullet trails (motion blur)
```javascript
// Add trail behind chappal bullets
var trailLen = Math.min(sp * 0.15, 12);
glow(c, '#7df9ff', 8);
c.strokeStyle = 'rgba(125,249,255,0.3)';
c.lineWidth = 2;
c.beginPath();
c.moveTo(-trailLen, 0);
c.lineTo(0, 0);
c.stroke();
```

### Particle motion blur
```javascript
// Add speed-based trails to explosion particles
if (speed > 50) {
  var trailLen = Math.min(speed * 0.08, 8);
  var ang = Math.atan2(p.vy||0, p.vx||0);
  c.globalAlpha = a * 0.3;
  glow(c, p.color||'#ffffff', 6);
  c.strokeStyle = p.color||'#ffffff';
  c.lineWidth = size * 0.7;
  c.beginPath();
  c.moveTo((p.x||0) - Math.cos(ang) * trailLen, (p.y||0) - Math.sin(ang) * trailLen);
  c.lineTo(p.x||0, p.y||0);
  c.stroke();
}
```

## Voice System

v5 includes baked ElevenLabs Urdu voice clips:
- `voiceBufs = { hit: [], kill: [], player: [] }` — arrays of AudioBuffers
- Base64-encoded MP3 data inline in the HTML
- Decoded on load via `AudioContext.decodeAudioData()`
- Fallback: `speechSynthesis.speak()` on transliteration text

**To enhance voice**: Add more clips to the arrays, adjust volume, or apply DSP processing (reverb, pitch shift) during decode.

## Common Pitfalls

1. **Don't rebuild from modular sources** — the production build is the single-file HTML. Modular `.js` files are for development only.

2. **Preserve base64 assets** — voice clips and sprite images are inline. When patching, edit only JavaScript functions, never the data arrays.

3. **Container webroot is read-only** — never `docker exec` to edit. Write through the host-side bind-mount path.

4. **`node -c` rejects `.html`** — extract `<script>` bodies to temp `.js` files for syntax checking.

5. **Update `ver.txt`** — the client checks this file to show update banners. Use descriptive version strings.

6. **Visual verification required** — "the file changed" ≠ "it renders". Always screenshot and analyze with vision.

## Related Skills

- `medusa-docker-services` — container deployment and bind-mount procedures
- `headless-chromium-render` — CDP harness for visual verification
- `p5js` — alternative canvas game framework (not used here)
