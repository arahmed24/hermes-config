---
name: medusa-docker-services
description: "Check or update Docker services on the medusa home server."
version: 0.1.0
author: Arthur
metadata:
  hermes:
    tags: [medusa, docker, home-server, updates]
    related_skills: [vllm-dash-recovery, proxmox-host-management]
---

# Medusa Docker Services

Medusa (10.0.50.120) runs ~16 services as docker-compose stacks (vaultwarden, nextcloud, searxng, homepage, vllm-dash, grafana, prometheus, ...). This is the general "is X up to date? / update X" flow. The vLLM dashboard has a deeper dedicated skill (`vllm-dash-recovery`).

### vLLM engine (metis) quick check — when "is it down / who's using it?" is asked
- **Never judge metis liveness by its PVE-managed IP**: `10.0.160.165` (and ares host `10.0.160.160`) sit on a VLAN not routable from the Mac or athena — ping/curl there 100%-fail even when the engine is perfectly healthy. Test by hostname instead: `http://metis:8001/v1/models` / `nc -z metis 8001` (192.168.1.165, UniFi LAN). Dead-by-IP + alive-by-hostname = routing, not a down server.
- Load & users: `GET metis:8001/metrics` — `num_requests_running` / `num_requests_waiting{reason="capacity"}` (queueing = agents sharing one engine), `request_success_total`, KV-cache hit share; plus `lsof -iTCP:8001 -sTCP:ESTABLISHED` on the Mac for client PIDs. Which Hermes agents point at it: `~/.hermes/config.yaml` + `~/.hermes/profiles/*/config.yaml` → `model.base_url` / `custom_providers` (default profile + `sema` both use `http://metis:8001/v1`).
- The dashboard's `/api/vllm` (medusa:8787) shows the same metrics; a down dashboard container is a `vllm-dash-recovery` job, not an engine problem. If medusa itself is unreachable, the VM is down — that's a PVE problem (see `proxmox-host-management`: `onboot: 0` + NFS boot race on athena), not a Docker one.

## Standing facts

- ssh: `ssh -i ~/.ssh/medusa_key -o BatchMode=yes root@10.0.50.120`. Medusa is **Debian 13 (trixie)**, not Alpine (2026-11 correction): cron = `/etc/cron.d/<name>` with a user field; the deploy recipe's `/usr/bin/python3` still holds.
- Stacks: compose projects under `/mnt/dockerdata/stacks/<name>/`; data volumes at `/mnt/dockerdata/<name>` mounted into containers (e.g. vaultwarden → `/data`). A tag bump never touches data — it's just pull + recreate. Known stacks (2026-11): caddy, homepage, localspeedtest, monitor, neon-drift, nextcloud, searxng, speedtest, tower, vaultwarden, vllm-dash, vikunja.
- External routing = Caddy labels in each compose file (`caddy: <fqdn>`) OR hand-written `/mnt/dockerdata/caddy/static/<name>.caddy` files (the top Caddyfile includes that directory). Hand-written files are the durable pattern — a label-driven site has been observed to vanish (domain dead, container alive = look for the `.caddy` file first, not the container). Public names resolve via wildcard DNS → medusa.
- UI: Dockge at `http://10.0.50.120:5001` (one project per stack; edit compose → save → Actions → Deploy = pull + `up -d`). Projects map to paths under `/mnt/dockerdata/stacks/` — a stack not shown in the Projects panel first needs a New Project pointed at its path. If the user asks "how do I do this in Dockge", give the UI steps (project → edit compose → save → Actions → Deploy) and let them do it; offer to run the same via SSH as the alternative, but default to walking them through their own tool.
- Vaultwarden admin panel: `https://vault.tranquillo.casa/admin` (separate from the client login).

## Deploying a NEW stack (not an update)

Full recipe — stack dir, compose skeleton, LAN-only Caddy site, secrets passing, first-request cert: `references/deploy-new-stack.md` (validated by the `tower` deploy).

## Procedure — new domain for an EXISTING service (no stack to deploy)

When the user wants a `*.tranquillo.casa` name for something already running somewhere else (LAN box, VM, `192.168.1.x:port`):

1. Probe reachability from medusa first: `curl -s -m 5 -o /dev/null -w '%{http_code}' http://<ip>:<port>/` (and hit `/docs` or an API root to see what it is — a 404 JSON body still proves the proxy target is alive).
2. Write `/mnt/dockerdata/caddy/static/<name>.caddy` — LAN-gated reverse_proxy to `http://<ip>:<port>` with `header_up Host {host}`. **Match Caddy 2.10's matcher syntax exactly** — see `references/caddy-matcher-rules.md` for the valid gate patterns; this Caddy build rejects several look-alike forms and each rejected form costs a failed reload.
3. `docker exec caddy caddy reload --config /etc/caddy/Caddyfile` → "adapted config to JSON" = accepted. On an adapt error, the file on disk is fine — the error names the exact line.
4. Verify the LAN path from the Mac: `curl -sk https://<name>.tranquillo.casa/<endpoint>` (`-k` — cert is Caddy's internal CA, not Let's Encrypt, for these names). **The allow-list/gate cannot be tested for public-IP clients from inside the house** — Mac and medusa both egress as private ranges. Hand the user the exact curl to run from their box (e.g. EC2) and treat the task as done only when they confirm.

## Procedure — publish a static file publicly behind a password (no new container)

For a one-off artefact (report, PDF, dashboard export) that needs a public name and a
password, **do not deploy a container** — Caddy serves it directly. This avoids recreating
the `caddy` container, which would briefly drop all ~15 sites and risks a cert/ACME hiccup.

Key enabler: the `caddy` container already has a **writable** mount —
`/mnt/dockerdata/caddy/data` → `/data` (rw). Put content in `/mnt/dockerdata/caddy/data/sites/<name>/`
and reference it as `/data/sites/<name>`. (`/etc/caddy/static` is mounted **ro** and is for
`*.caddy` config only — never put content there, the `import /etc/caddy/static/*.caddy`
glob would try to parse it as config and break every site.)

1. Generate the password and bcrypt hash **locally** so the plaintext never appears in a
   command line, the remote host, or shell history:
   `python3 -c "import bcrypt; ..."` with `bcrypt.gensalt(14)` (Caddy's default cost is 14).
   Store the plaintext at `~/.hermes/secrets/<name>-password.txt`, `chmod 600`. Build the
   `.caddy` file locally with the hash interpolated, then `scp` it — same discipline as
   `scp`-then-run on medusa generally.
2. Site block (`basic_auth` is the 2.8+ spelling of `basicauth`; this is Caddy 2.10):

```caddy
<name>.tranquillo.casa {
	basic_auth {
		<user> <bcrypt-hash>
	}
	root * /data/sites/<name>
	encode gzip
	file_server
	header {
		X-Content-Type-Options "nosniff"
		X-Robots-Tag "noindex, nofollow, noarchive"
		Referrer-Policy "strict-origin-when-cross-origin"
	}
}
```

   Add `X-Robots-Tag: noindex` whenever the artefact is private/proprietary — a password
   keeps people out but does nothing to stop search-engine indexing of the URL.
3. `docker exec caddy caddy validate --config /etc/caddy/Caddyfile` (expect
   `Valid configuration`) → then `caddy reload --config /etc/caddy/Caddyfile` (expect
   `adapted config to JSON`).
4. Verify all four states, from the Mac: no creds → **401**, wrong password → **401**,
   correct password → **200**, and `cmp -s` the served bytes against the source file —
   byte-identical, not just a 200. Confirm the `X-Robots-Tag` header is present.
5. **Name the file `index.html`** so `file_server` serves it at `/`; keep the original
   filename as a second copy for a clean download link.

If the site block adapts and a **Let's Encrypt cert is issued** (`issuer=O=Let's Encrypt`,
`SSL certificate verify ok`), the public inbound path is proven — ACME had to reach medusa
from the internet. That is the strongest public-reachability evidence available from inside
the house; the one thing that still cannot be tested locally is a client hitting the public
IP (hairpin NAT), so hand the user the URL to confirm.

## Procedure — update content served by a container (e.g. neon-drift game build)

For static-content containers (nginx serving a single HTML/game build), the content is a bind mount — update it on the host, not inside the container:

1. **Back up before touching anything** — the user's standing gate for any live-build edit. Back up at every layer so a mistake at one level is recoverable: (a) host bind-mount dir (`/mnt/dockerdata/stacks/<name>/www/index.html.backup-<date>`), (b) medusa host (`/root/backups/`), (c) local copy. Confirm sizes match the live file before proceeding.
2. Identify the bind mount: `docker inspect <container> --format '{{range .Mounts}}{{.Source}} -> {{.Destination}}{{"\n"}}{{end}}'`.
3. Edit/rebuild the content on the host (source modules → single-file build), syntax-check, then copy into the bind-mount dir.
4. Verify the served file changed: `curl -s http://<ip>:<port>/ | head` (check the new marker), then render headless (CDP harness or headless Chrome) and visually confirm via screenshot — "the file changed" ≠ "it renders".

## Pitfalls

- **Container webroots are often read-only bind mounts** — `cp` inside the container fails with "Read-only file system". Never edit content in-place via `docker exec`; write through the host-side bind-mount path from `.Mounts` instead.
- **`node -c` rejects `.html`** (`ERR_UNKNOWN_FILE_EXTENSION`). To syntax-check a single-file HTML build, extract each `<script>` body to a temp `.js` and `node -c` those, or load the file headless in Chrome and assert zero console errors — a build that was never loaded in a browser is unverified, no matter how it was assembled.
- **Single-file HTML builds with inline base64 assets**: when patching a large single-file build, use `patch` with exact function signatures (grep for `function drawX` to locate line ranges). The file may contain base64-encoded images, audio clips, or other inline assets — preserve these by editing only the JavaScript functions, not the data arrays. **Never deploy a concatenation of modular source files** — the `.js` modules lack the inline assets and produce a ~10× smaller file that loads clean but renders blank. Size-check before deploy: the build must be the same order of magnitude as the live file.
- **Version markers**: update `ver.txt` alongside `index.html` when deploying new builds — the client checks this file to show update banners. Use descriptive version strings (e.g., `v6-enhanced`) so users know what changed.
- **NEON DRIFT game builds**: For the single-file HTML5 canvas game (geteven.tranquillo.casa), see `references/neon-drift-build.md` for the complete build, deploy, and graphics enhancement workflow.
- Compose env values containing `$` are escaped as `$$` (the vaultwarden admin-token hash is stored as `$$argon2id$$...`). When editing the file, do NOT "fix" those double-dollars — they are correct; unescaping them breaks the value.
- **Never echo credentials or their hashes into chat.** If the user pastes one (admin-token hash, password, key), treat it as exposed: offer to rotate — generate a new hash, swap it into the compose file, keep the plaintext with the user only. A hash alone is low-risk, but rotation is cheap and it's the user's standing expectation for secret handling.
- A `docker compose` stack dir found via labels may live under `/mnt/dockerdata/stacks/` with a different folder name than the container — trust the label, not the name.
- Version check ≠ upgrade: "check if there's an update" ends at the report. Only edit the compose file after explicit go-ahead.

## Procedure — "is X up to date?"

1. `docker inspect <container> --format '{{.Config.Image}}'` → current version (image name can differ from container name; `docker ps` to map).
2. Upstream latest: GitHub API. **Repo ≠ image name** — e.g. the `vaultwarden/server` image is built from a differently-named repo (as of 2026-09 the `vaultwarden/*` GitHub org no longer resolves at all). If the API returns an error object (JSON string, not a list), the repo moved — find the current one. **When GitHub is a dead end entirely, Docker Hub is authoritative for a container image:** `https://hub.docker.com/v2/repositories/<image>/tags?page_size=10` gives the real latest tag + dates (e.g. vaultwarden/server `1.37.2`), even if no upstream repo can be found. Pair with a SearXNG search of the release notes for what changed between versions.
3. **Take latest from the `/releases?per_page=5` list (first non-prerelease entry), NOT `/releases/latest`** — the latest-pointer can be years stale while the list shows the real current release. Parse defensively: `isinstance(d, list)` before iterating (error objects crash list-assuming code with `'str' object has no attribute ...`).
4. Read the release notes between current and latest; separate security fixes from cosmetics. Report: current vs latest, what the delta contains in one line, and a recommendation (security = "apply soon"; cosmetic = "your call").

## Procedure — upgrade

1. Locate the compose file: `docker inspect <c> --format '{{index .Config.Labels "com.docker.compose.project_config_files"}}'` — don't guess the path.
2. Edit ONLY the image tag. Leave env, volumes, labels untouched.
3. `cd <stackdir> && docker compose pull && docker compose up -d` (or Dockge: save the edit → Actions → Deploy). A few seconds of downtime is normal; clients retry on their own.
4. Verify: `docker inspect --format '{{.State.Status}} {{.Config.Image}}'` (running + new tag) and hit the service endpoint (public name via Caddy) → 200/healthy.

## Vikunja 2.x (tasks.tranquillo.casa, deployed 2026-11-02)

- 2.x is a **single container** (`vikunja/vikunja:2.7.1` — no separate service/postgres; SQLite at `/db/vikunja.db`, files at `/app/vikunja/files`); port 3456. Repo moved to `go-vikunja/vikunja`; the `vikunja/service` image no longer exists.
- **Every CLI command** (`user create`, `dump`, `healthcheck`, …) needs `VIKUNJA_SERVICE_PUBLICURL` set, else: `service.publicurl is required when cors.enable is true`. Binary inside the running container = `/app/vikunja/vikunja` (not on PATH — `docker exec vikunja vikunja …` fails; compose healthcheck needs the full path).
- Image runs as **uid 1000**: chown 1000:1000 every bind dir it writes (files, db, backups) or it crash-loops on storage validation.
- **calDAV is at `/dav/`** (not `/caldav` — that path falls through to the SPA catch-all and returns the index HTML with 200, a silent trap). Auth = username + per-user calDAV token (Settings → calDAV; token shown once at creation, GET returns it blanked).
- **`user set-admin` is Pro-gated in 2.7.1** ("admin-panel license feature is not active"). A single-user instance doesn't need it (the first user does everything via their own user API); do NOT flip `is_admin` in the DB to bypass the license gate. Pro license only if a second user joins or the admin UI is wanted.
- Backup: `/mnt/dockerdata/stacks/vikunja/vikunja-backup.sh` via `/etc/cron.d/vikunja-backup` daily 03:00 — official `vikunja dump` (config+db+files zip) → `/mnt/dockerdata/vikunja/backups`, 14-day retention, log in backup.log.
- Dockge (`:5001`) project list lives in a live SQLite (`/mnt/dockerdata/dockge/data/dockge.db`) — never hand-edit; register new stacks via the UI (New Project → path) or via its API with the user's own auth token.
- **2.x API** (docs site is JS-rendered — curl only gets the shell; the running instance serves its OpenAPI spec at `/api/v2/openapi.json`, that is the authoritative reference): login is **`POST /api/v2/login`** with JSON `{username, password}` → bearer token (the 1.x path `/api/v2/auth/local/login` 404s); current user = `GET /api/v2/user` (carries `is_admin`); rename a user = `vikunja user update <oldname> --username <new>` (positional target, works while the user has sessions); calDAV token is created via `POST /api/v2/user/settings/token/caldav` — the token value appears ONLY in that one response, so capture it in the same call.
