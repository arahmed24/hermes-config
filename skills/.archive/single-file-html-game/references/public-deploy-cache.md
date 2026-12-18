# Public deploy + client-cache self-update (single-file HTML games)

For games the user plays over the internet (cellular, any network) rather than as a Telegram file attachment.

## Deploy target (this user's network)

Medusa box (10.0.50.120, SSH `~/.ssh/medusa_key`):
- Docker stack dir `/mnt/dockerdata/stacks/<name>/`: `compose.yaml` with nginx (alpine) on `0.0.0.0:<port>:80`, read-only volume → `www/` (holds `index.html` + support files), wget healthcheck.
- Caddy static snippet in `/mnt/dockerdata/caddy/static/<domain>.caddy`:
  ```
  <domain> {
      reverse_proxy http://10.0.50.120:<port> {
          header_up Host {host}
      }
      header {
          Cache-Control "no-store, no-cache, must-revalidate, max-age=0"
          Pragma "no-cache"
          X-Content-Type-Options "nosniff"
      }
  }
  ```
  → `docker exec caddy caddy reload --config /etc/caddy/Caddyfile` (caddy has no host binary; validate/reload inside the container). TLS is automatic (LE DNS challenge) — a 000/curl failure for ~30s right after reload is the cert still provisioning, not a bug.
- Redeploy = one `scp` of the built HTML → `www/index.html`, then `chmod 644` (scp preserves a local 600 and nginx returns 403).

## The self-update pattern (built into neon-drift; keep it in every version)

Rationale: no amount of cache headers reaches an already-open tab; only a query-string URL change guarantees a fresh fetch. So the page detects staleness and tells the user itself:

1. Injected tail `<script>` (file://-guarded, so it never breaks the Telegram-file use case):
   - `BUILD = 'vN'` constant, rendered as a ~10px low-opacity badge bottom-right — instant version fingerprint for the user and for your screenshots.
   - Every ~1.5s once and ~30s thereafter: `fetch('/ver.txt?ts=' + Date.now(), {cache:'no-store'})`; **skip when `location.protocol` is not http(s)** (relative fetch on file:// throws and pollutes pageerror checks).
   - On mismatch: fixed bottom banner "New version ready (vN) — tap to update" with a button → `location.href = '/index.html?r=' + Date.now()` (timestamp query = uncacheable).
2. `/ver.txt` = plain text file with the current version string. Use the `.txt` extension — nginx may not serve extensionless paths as static files. Caddy's no-store (all paths) keeps it fresh.
3. **Redeploy ritual (3 steps, every time):** bump BUILD in the builder → scp index.html + chmod 644 → `printf 'vN' > www/ver.txt` + scp. Every older open copy on the internet announces the new version within 30s and updates on one tap.

## Diagnosing "still see the old version"

Order that works:
1. `curl -sk` the live URL: grep a marker string from the newest build (a label, a constant), compare `size_download` against the local file, check `Last-Modified`. Server wrong → redeploy. (Almost never the case.)
2. Server right → the user's tab holds an intermediate build. Their screenshot is the fingerprint: list which features are new vs old in it (e.g. new bullet shape + old powerup labels = the deploy from the version in between). Say which one they hold, then give the one action: fully quit Safari (swipe the app away, not just the tab) and tap the versioned URL.
3. Don't loop explanations — after one full explanation plus a concrete link, the self-update banner takes over: it will surface on their old copy the next time it polls, so even a non-compliant user self-heals.

## Pitfalls

- Path-scoped header blocks (`@x path /`) only match the exact root — `/index.html` and query variants bypass them; use an unscoped `header` block for single-page deploys.
- `docker exec caddy caddy validate` can warn about an `X-Forwarded-Proto` you didn't write — the running Caddyfile is assembled from multiple snippets; check the assembled config, not just your own file, before "fixing" a header that isn't yours.
- The versioned-URL trick (`?v=N`) alone is not enough on its own: it only helps users who type/tap the new link; the poll+banner is what converts the users sitting in old tabs. Ship both.
