# Deploying a New Stack on Medusa

Complete recipe, validated by the `tower` deploy (Flask+SQLite PWA at tower.tranquillo.casa). Run everything from the Mac.

## Layout

- Stack dir: `/mnt/dockerdata/stacks/<name>/` — Dockerfile, compose.yaml, app files. **Build context = the stack dir**, so COPY paths are relative to it (`COPY app/app.py .`, not `COPY app.py .` — a wrong path fails the build with "not found").
- Data: `/mnt/dockerdata/<name>/` mounted into the container (e.g. `/data`). State lives here; rebuilds never touch it.
- Caddy site: hand-written `/mnt/dockerdata/caddy/static/<name>.caddy` (the top Caddyfile includes that directory).
- All `*.tranquillo.casa` → medusa via wildcard home DNS; publishing a name = writing the `.caddy` file, no A record needed.

## Steps

1. `ssh -i ~/.ssh/medusa_key -o BatchMode=yes root@10.0.50.120 'mkdir -p /mnt/dockerdata/stacks/<name>/... /mnt/dockerdata/<name>'`
2. `scp` app files + Dockerfile into the stack dir.
3. Write compose.yaml + `.caddy` **with a small script that runs ON medusa**, not heredocs: the terminal tool mangles `$(...)` in local commands, and inlining secrets in the ssh command line leaves them in logs. Pattern: scp the secrets file to `/tmp/x.env` plus a generator script, then remotely `env $(grep -v '^#' /tmp/x.env | xargs) /usr/bin/python3 /tmp/gen.py && rm -f /tmp/x.env /tmp/gen.py` (remote bash does the substitution; hex secrets have no spaces so xargs is safe).
4. `cd /mnt/dockerdata/stacks/<name> && docker compose build && docker compose up -d`.
5. `docker exec caddy caddy reload --config /etc/caddy/Caddyfile` — "adapted config to JSON" = success; warnings about unrelated sites are noise.
6. Verify from the Mac: `curl -s https://<name>.tranquillo.casa/health`. **The very first request can fail — that's Caddy doing the Let's Encrypt issuance. Retry a few seconds later; it's strict-TLS-clean after.**

## compose.yaml skeleton

```yaml
services:
  <name>:
    build: .
    image: <name>:latest
    container_name: <name>
    restart: unless-stopped
    environment: { ... }
    volumes:
      - /mnt/dockerdata/<name>:/data
    networks: [docker_public]     # external network, Caddy-facing
    healthcheck:
      test: ['CMD','python','-c','import urllib.request;urllib.request.urlopen("http://localhost:<port>/health")']
      interval: 30s
      retries: 3
      start_period: 15s
networks:
  docker_public:
    external: true
```

- `docker_public` is the Caddy-facing bridge — external, never recreated.
- python:slim images have **no curl** — a curl healthcheck or `docker exec <c> curl` fails; use python's urllib.

## Caddy site skeleton (LAN-only, for personal tools)

```caddy
<name>.tranquillo.casa {
    @notlan not remote_ip private_ranges
    respond @notlan "Forbidden" 403

    encode gzip

    reverse_proxy http://<container>:<port> {
        header_up Host {host}
    }
}
```

## Pitfalls

- **Label-generated Caddy sites can vanish; hand-written `static/*.caddy` files don't.** A `.tranquillo.casa` name going dead (curl 000) while the container answers on its internal port = missing `.caddy` file. That is exactly how SearXNG went down (service healthy on :8080, domain dead). Diagnose the file first, the container second.
- Never delete a SQLite file out from under a live server: it recreates an empty schema-less file and everything 500s. Order: kill → wipe → start → test.
- Containers that call back to the Mac **by IP**: the Mac's IP has changed before (10.0.10.193 → 10.0.10.118). If a medusa service suddenly can't reach the Mac, `ifconfig` on the Mac before suspecting the container.
- `docker compose up -d` after a rebuild recreates the container when the image changed; "Up (healthy)" is a good sign but still hit the public URL.
