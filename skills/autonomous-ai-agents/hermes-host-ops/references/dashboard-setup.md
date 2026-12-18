# Dashboard setup (LAN access, basic auth)

Verified end-to-end 2026-09-06 (git install, port 9119, user `asif`).

## 1. Build the web dist (once per code swap)

```bash
cd ~/.hermes/hermes-agent/web && npm run build
```
Outputs into `~/.hermes/hermes-agent/hermes_cli/web_dist/` (vite; `node_modules` already vendored; ~1.8s). The `hermes dashboard` command also auto-builds in interactive contexts, but run it explicitly first so a mid-setup failure is visible.

## 2. Auth config (bundled `basic` provider)

```bash
cd ~/.hermes/hermes-agent
H=./venv/bin/hermes
# hash with the repo venv (system python can't import repo code)
./venv/bin/python -c "from plugins.dashboard_auth.basic import hash_password; print(hash_password('THE_PASSWORD'))"
$H config set dashboard.basic_auth.username <user>
$H config set dashboard.basic_auth.password_hash '<scrypt$...>'
```

- If `plugins.disabled` in config.yaml contains `basic`, run `$H plugins enable basic` first — configured-but-disabled credentials fail SILENTLY (the startup error message names this case).
- Verify the hash yourself before launching: `./venv/bin/python -c "from plugins.dashboard_auth.basic import _verify_password; ..."` (public API is `hash_password` only; `_verify_password` is module-private but stable).
- Password custody: write plaintext to `~/.hermes/secrets/dashboard-password.txt` (chmod 600), send the value in chat once, delete any temp copies.
- Never hand-edit config.yaml for this — `hermes config set` only (stray indent corrupts the live gateway's YAML parse).

## 3. Launch (daemon)

```bash
cd ~/.hermes/hermes-agent && exec ./venv/bin/hermes dashboard --host 0.0.0.0 --port 9119 --no-open
```
Run via `terminal background=true`, **no notify** (server that never exits). Non-loopback bind engages the auth gate; with no provider registered it refuses to start with an actionable message (read it — it distinguishes missing provider vs disabled provider).

## 4. Verify (login API is non-obvious — the body REQUIRES `provider`)

```bash
lsof -nP -iTCP:9119 -sTCP:LISTEN                                   # listening on 0.0.0.0
curl -s -o /dev/null -w '%{http_code}' http://<lan-ip>:9119/       # 302 = gate engaged (NOT open)
curl -s http://<lan-ip>:9119/api/auth/providers                    # [{"name":"basic",..."supports_password":true}]
curl -s -X POST http://<lan-ip>:9119/auth/password-login \
  -H 'Content-Type: application/json' \
  -d '{"provider":"basic","username":"<user>","password":"<pw>"}'   # {"ok":true,"next":"/"} + session cookies
# wrong password → 401; missing "provider" field → 422 (schema error, not an auth answer — do not misread it)
```

## Pitfalls

- The dashboard is **manual-serve**: not under launchd, no auto-restart, and `hermes update` stops it before the code swap (its `--plan` output lists it as "stop before code swap, relaunch with recorded launch args"). Relaunch with the same args after any update or reboot if the user wants it back.
- LAN-only = plain HTTP. Fine on the home network; never use from public Wi-Fi, and it's unreachable from outside the LAN anyway. For phone access beyond the LAN the clean path is a Caddy site on medusa under the `*.tranquillo.casa` wildcard — but that is a DNS/routing change: get explicit user confirmation first, and the auth gate still applies either way.
- The `--no-open` flag matters on headless/SSH contexts (no browser to open); `--skip-build` is only for non-interactive environments that already have a dist.
