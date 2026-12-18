---
name: "proxmox-host-management"
description: "Manage home Proxmox VE hosts: VMs, node health, storage."
---

# Manage Proxmox VE hosts

Trigger: user wants to start/stop/reboot/shutdown a VM, inspect node health / disks / storage, or set up Proxmox API access on a home PVE host.

## Auth — API token only, never a password
- Creds live in `~/.openclaw/workspace/secrets/proxmox-cred` (keep `chmod 600`):
  ```
  user=<user@realm>!<tokenid>
  host=<ip>:8006
  token=<secret>
  ```
- If no valid cred exists, ask the user to create one in the PVE UI: **Datacenter → API Tokens → Add** — set a Token ID (e.g. `hermes`), a role (PVEAdmin for full host control), no expiry. They paste back **only the Secret** (shown once, never re-displayed). Never ask for / store the account password; a stale password-based cred that 401s gets replaced by a token, not retried.
- The **secret is a bare UUID, not a JWT** — do not decode it or check for `exp`/`username` claims; that path is a dead end.
- The `user=` value is exactly `<user@realm>!<tokenid>` — read it from the **User** column of the token table in the PVE UI. Guessing the realm (`@pam` vs `@pve` vs a bare `@pve!id`) yields 401 even with the correct secret; the User string is the source of truth.
- Test a token with a cheap read: `GET /api2/json/nodes` returning HTTP 200 = authenticated.

## Client — tools/pve/pve.py
- `-h <name>` selects the host, where name is one of `hestia`, `ares`, `athena`; it picks both the cred file (`secrets/proxmox-<name>`, except `hestia` → `proxmox-cred`) and that host's default node. Without `-h` it uses hestia.
- `python3 tools/pve/pve.py [-h ares]` — that host's summary (stats + VMs + storage).
- `pve.py [-h <name>] nodes` — all cluster nodes. `pve.py vms [NODE]` — VM list with status/mem/vcpu. `pve.py vm <id> [NODE]` — one VM detail.
- `pve.py start|stop|shutdown|reboot <id> [NODE]` — VM lifecycle (POSTs `/qemu/<id>/status/<action>`). `pve.py GET|POST /api/path [k=v ...]` — raw escape hatch.
- A host's node name usually equals its key, but don't assume — the script's HOSTS map is the source of truth, and a new host must be added there (cred file + node name) before `-h` will accept it.
- The script skips TLS verification (self-signed PVE cert) — a cert error is NOT an auth failure.

## PVE API gotchas (verified)
- Base path is `/api2/json/...` (not `/api/json`). Auth header: `Authorization: PVEAPIToken=<user>=<token>`.
- Every response is an envelope `{"data": <payload>}`; on error `data` is `null` and the reason is in `message`/`error` with an HTTP code. The client unwraps `data` — when it comes back `None`, read the HTTP code, don't iterate.
- **`GET /nodes/<n>` returns a list of subresource names** (aplinfo, config, disks, hardware, lxc, qemu, storage, …), NOT the node object. Node stats live at `/nodes/<n>/status`; a VM at `/nodes/<n>/qemu/<id>`; disk inventory at `/nodes/<n>/disks/list`; storage at `/nodes/<n>/storage/list`.
- **A grant on the Datacenter root `/` (even full `Administrator`) is NOT enough for node-scoped reads.** The root grant covers datacenter-level paths like `/nodes`; node paths need their own grant. Two signatures of the missing node grant, depending on PVE build: some endpoints 403 with "Permission check failed … Sys.Audit" (e.g. `/nodes/<n>/status`, `/config`, `/disks/list`), others quietly return **HTTP 200 with `data: []`** (e.g. `/nodes/<n>/qemu`, `/lxc`, `/storage`, `/cluster/resources`) — that empty-with-200 is the token lacking the node path, NOT an empty node. Distinguish by HTTP code + whether `data` is empty, before concluding a node has no VMs. Fix for either = add a SEPARATE grant on the **node path** (`/nodes/<n>`, PVEAdmin, Propagate on) in the Permissions page. Until then: node CPU/mem/disk stats are unavailable and VM/CT lists look empty — but start/stop (VM.* perms) still work, so don't declare the token broken just because `/status` 403s or `/qemu` returns [].
- **Standalone (non-cluster) PVE hosts 501 `/cluster/nodes` and `/pveversion`** — that's expected, not an error. Query a standalone via `/nodes/<n>/...` and `/cluster/resources` (the latter still returns the node row). Cluster hosts support `/cluster/nodes`.

## Known hosts (this home — confirm before targeting)
- **192.168.1.160** = PVE host **"ares"** (Threadripper TRX40 / 3960X, AMI Aptio UEFI P1.88C, no BMC/IPMI; vLLM box "metis" at `192.168.1.165` is a QEMU VM ON it). **MOVED to the UniFi LAN 2026-09-22** (old PVE-VLAN `10.0.160.160` is dead) — SSH `root@192.168.1.160` via `~/.ssh/ares_key` works. `secrets/proxmox-ares` points at `192.168.1.160:8006` (hermes token, Sys.Audit only). **Power-on after AC loss (2026-09-22, confirmed from the official TRX40 Creator manual):** `Advanced` → **`Onboard Devices Configuration`** → **`Restore on AC/Power Loss`** = Power Off [default] / Power On — it is NOT under ACPI/APM, which is why it's easy to miss. Manual: `download.asrock.com/Manual/TRX40 Creator.pdf`. To check vLLM: `GET http://metis:8001/v1/models` and `/metrics` (`vllm:num_requests_running/waiting` = live load); from Mac `lsof -iTCP:8001 -sTCP:ESTABLISHED` lists connected local agents (Hermes default gateway + sema profile).
- `.211` = PVE host **"hestia"** (renamed from `homesrv02` on 2026-09-05; Lenovo SE350, i5-8600T). `secrets/proxmox-cred`, hermes token, PVEAdmin — working node-path + `/vms/` grants, so its `/qemu` shows VMs: **101 = Home Assistant** (the HA service at `.221:8123` is this VM), 100/102 = UniFiServer (stopped).
- `10.0.50.100` = PVE host **"athena"** (Lenovo, 10 GbE, SRV VLAN; standalone — NOT in the ares/hestia cluster). `secrets/proxmox-athena`, hermes token, admin; node-path + `/vms/` grants added 2026-09-05. VMs: 100 = thunder (TrueNAS), 101 = medusa. **Its FQDN `athena.tranquillo.casa` does not resolve from the Mac — always use the IP.** medusa has **`onboot: 0` by design** (its disk is on NFS `proxmox` from 10.0.50.110): auto-start is systemd unit `start-medusa-after-nfs.service` → `/usr/local/sbin/start-medusa-after-nfs.sh`, which waits for storage active then `qm start 101` with a retry loop (10 tries / 30s backoff, added 2026-09-09 — a one-shot version timed out in QEMU on a post-boot NFS race and left medusa stopped; pre-fix copy at `.bak-20260909`). No cron involved.
- `.201` = another PVE host, often down/rebooting.
- Do not assume which node a workload runs on from a host name — confirm the target node with the user and list its `/qemu`/`/lxc` before acting.

## Renaming a PVE node (PVE 9 / pmxcfs) — proven 2026-09-05 on hestia (ex-homesrv02)
- A PVE node's name = the OS hostname, and in PVE 9 the config lives in a SQLite DB (`/var/lib/pve-cluster/config.db`) behind a FUSE mount (`pmxcfs`) at `/etc/pve`. **There is no on-disk per-node config directory and no REST call to rename a node.** `/etc/pve` contents are a virtual view — `mv`/`rm` on it fights the FUSE layer and corrupts the view (symptom: `pve-cluster` fails to start with "missing directory inode", pveproxy loses its cert, and `/root/.ssh/authorized_keys` — a symlink into `/etc/pve` — dangles, locking out ALL SSH).
- **Procedure that works (standalone node):** (1) full backup: copy `config.db` + snapshot the `/etc/pve` FUSE view; (2) `systemctl stop pve-cluster pveproxy` + `umount /etc/pve`; (3) in the DB, one transaction: `UPDATE tree SET name='<new>' WHERE inode=<real-node-inode>` and `DELETE` the ghost node inode **and all its descendant inodes** (pmxcfs auto-creates an empty ghost entry when the hostname changes first — deleting only the parent orphans children and breaks DB load: "missing directory inode"); (4) `PRAGMA wal_checkpoint(TRUNCATE)`; (5) `hostnamectl set-hostname <new>` + update `/etc/hosts`; (6) start `pve-cluster` (remounts FUSE, builds the tree from the DB), then `pveproxy`; (7) **reboot the host** — pveproxy's node map can then report `status: "unknown"` in `/nodes` even with a fully healthy node; a reboot fixed it and the node reports `online`. VMs never stop during any of this; verify with `qm list` and the API at each step.
- **Rollback is always safe:** restore the backed-up `config.db`, set the hostname back, start services — VMs are never affected (guests don't depend on the config mount while running).
- SSH access to the box: `~/.ssh/athena_key` works as root on hestia (and athena); `~/.ssh/medusa_key` works as root on medusa (10.0.50.120, Docker 29, VM 101 on athena) — use BatchMode=yes, no `timeout` cmd on it (Alpine). ha_key does not work anywhere.
- **medusa Docker deploy pattern** (8+ stacks: nextcloud, caddy, homepage, vaultwarden, neon-drift, monitor, speedtest, vllm-dash, searxng): compose files in `/mnt/dockerdata/stacks/<name>/compose.yaml`, app data in `/mnt/dockerdata/<name>/`, containers join external network `docker_public`, Caddy routes via labels `caddy: <hostname>` + `caddy.reverse_proxy: '{{upstreams PORT}}'` (all `*.tranquillo.casa` wildcard → medusa, so new names need no DNS change). Never heredoc YAML through ssh (quoting breaks healthcheck arrays) — write files locally, scp, `mv` into place. No `timeout` binary on medusa.
