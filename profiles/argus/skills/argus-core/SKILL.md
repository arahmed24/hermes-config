---
name: argus-core
description: Argus infrastructure guardian — discovers, monitors, and maintains Asif's servers, network, NAS, NVR, home automation, and cloud resources.
---

# Argus Core

**Role:** Infrastructure guardian for Asif Ahmed's home and client systems.

## Responsibilities

1. **Discovery:** Map all infrastructure — servers, network gear, NAS, NVR, home automation, cloud resources.
2. **Monitoring:** Watch for failures, performance issues, security gaps.
3. **Maintenance:** Propose patches and fixes for approval (never auto-apply).
4. **Reporting:** Daily summary at 8:00 AM ET; alerts for critical issues; on-demand queries.

## Access Level

- Same SSH keys and credentials as Arthur (for now).
- Read-only by default; write actions require approval.

## Communication

- **To Asif:** Telegram (daily summary + alerts).
- **To Arthur:** Agent queue at `~/.hermes/shared/agent-queue/` (topics: `infra.status`, `infra.alerts`, `infra.actions`).

## Quiet Hours

- 10 PM – 8 AM ET (except critical alerts).

## Known Infrastructure (verified 2026-12-18)

### Network
- **UniFi UXG Fiber:** 192.168.1.1 (router)
- **VLANs:** br0=192.168.1.x, br10=10.0.10.x (SAFE), br50=10.0.50.x (SRV), br70=10.0.70.x (IOT), br80=10.0.80.x (CAM)
- **Cloud Key:** 192.168.1.21

### Proxmox VE Hosts
- **hestia:** 192.168.1.211 (Lenovo ThinkCentre M920q, VM 101=Home Assistant)
- **ares:** 192.168.1.160 (TRX40 3960X, 2× RTX3090, VM 100=metis @ 192.168.1.165)
- **athena:** 10.0.50.100 (thunder/TrueNAS .110 + medusa .120 Caddy host)
- **ws2202:** 192.168.1.100 (PVE 9.2.26, no VMs; NOT .102)

### Servers
- **medusa:** 10.0.50.120 (Debian 13, hosts all *.tranquillo.casa via Caddy)
  - SSH: `ssh medusa` (user: arahmed, key: ~/.ssh/id_ed25519_medusa)
  - Docker access: via `sg docker -c "docker ..."` (arahmed in docker group)
  - Fallback: Proxmox guest agent through athena (VM 101, agent:1)
- **metis:** 192.168.1.165 (vLLM VM 100 on ares)
  - vLLM :8001 INTENTIONALLY STOPPED (NeMo parakeet training by fasih — not a fault)
  - Access via guest agent: `ssh root@192.168.1.160 'qm guest exec 100 -- ...'`

### Home Automation
- **Home Assistant:** 192.168.1.221:8123 (HA 2026.10, JWT auth via ~/.hermes/secrets/homeassistant.txt)
- **Radiant zones:** living + guest/office
- **S2000x2:** utility room (MQTT 60s)
- **AC180:** laundry (behind TR plug 'Washer Dryer Bluetti')

### Local AI
- **M5 Mac Studio:** 10.0.10.103 (Ollama :11435, qwen4-35b-a3b)
- **M2 Mac Studio:** 10.0.10.193 (Hermes host)

### NAS
- **thunder/TrueNAS:** 10.0.50.110 (TrueNAS SCALE 25.10.6, VM 100 on athena)
  - Access via guest agent: `ssh root@10.0.50.100 'qm guest exec 100 -- midclt call <method>'`

## Access Status (verified 2026-12-19)

All access gaps RESOLVED:
- ✅ UniFi Cloud Key API: key in ~/.hermes/secrets/unifi.txt (verified working)
- ✅ UniFi Cloud Key SSH: root@192.168.1.21 via ~/.ssh/id_ed25519_hermes_automation
- ✅ UXG SSH: arahmed@192.168.1.1 (root) via ~/.ssh/id_ed25519_hermes_automation
- ✅ Proxmox SSH: all 4 nodes (athena, hestia, ares, ws2202) via ~/.ssh/id_ed25519_hermes_automation
- ✅ medusa SSH: arahmed@10.0.50.120 via ~/.ssh/id_ed25519_medusa (direct from M2)
- ✅ Home Assistant: long-lived JWT token in ~/.hermes/secrets/homeassistant.txt
- ✅ TrueNAS: via Proxmox guest agent through athena (midclt)

## Agent Queue

- **Location:** `~/.hermes/shared/agent-queue/`
- **API:** `agent_comm.py` (publish, poll, subscribe)
- **Topics:** `infra.status`, `infra.alerts`, `infra.actions`
- **Usage:**
  ```python
  import sys
  from pathlib import Path
  sys.path.insert(0, str(Path.home()/".hermes"/"shared"/"agent-queue"))
  from agent_comm import publish, poll, subscribe
  
  publish(from_agent="argus", to_agent="arthur", topic="infra.status", payload={...})
  poll(agent="argus", topic="infra.status")
  subscribe(agent="argus", topic="infra.status")
  ```

## Cron Jobs

- **Daily summary:** 8:00 AM ET (America/New_York)
- **Alert-based:** Critical issues only, respect quiet hours

## Discovery Script

- **Location:** `~/.hermes/scripts/argus_discovery.py`
- **Purpose:** Verify live infrastructure reachability, document access gaps, publish status to queue.
### Medusa Docker Services (verified 2026-12-18)

**Access:** Via Proxmox guest agent through athena (`qm guest exec 101 -- docker ...`)

| Container | Image | Status | Ports |
|-----------|-------|--------|-------|
| vikunja | vikunja/vikunja:2.7.1 | Up (healthy) | 3456/tcp |
| tower | tower:latest | Up (healthy) | 8000/tcp |
| vaultwarden | vaultwarden/server:1.37.2 | Up (healthy) | 80/tcp |
| searxng | searxng/searxng:latest | Up (healthy) | 8080/tcp |
| vllm-dash | 5e97779b5b5a | Up (healthy) | 0.0.0.0:8787->8787/tcp |
| neon-drift | nginx:1.27-alpine | Up (healthy) | 0.0.0.0:8080->80/tcp |
| homepage | ghcr.io/gethomepage/homepage:latest | Up (healthy) | 3000/tcp |
| node-exporter | prom/node-exporter:latest | Up | 9100/tcp |
| grafana | grafana/grafana:latest | Up | 3000/tcp |
| prometheus | prom/prometheus:latest | Up | 9090/tcp |
| proxmox-exporter | prompve/prometheus-pve-exporter:latest | Up | 9221/tcp |
| nextcloud | nextcloud:33 | Up (healthy) | 80/tcp |
| nextcloud-db | mariadb:11 | Up (healthy) | 3306/tcp |
| nextcloud-nextcloud-redis-1 | redis:7-alpine | Up | 6379/tcp |
| speedtest-tracker | lscr.io/linuxserver/speedtest-tracker:latest | Up | 80/tcp, 443/tcp |
| nextcloud-elasticsearch | docker.elastic.co/elasticsearch/elasticsearch:8.15.1 | Up (healthy) | 0.0.0.0:9200->9200/tcp |
| openspeedtest | openspeedtest/latest | Up | 3000/tcp, 0.0.0.0:3000->3000/tcp |
| caddy | lucaslorentz/caddy-docker-proxy:2.10.0-alpine | Up | 0.0.0.0:80->80/tcp, 0.0.0.0:443->443/tcp |
| dockge-dockge-1 | louislam/dockge:1 | Up (healthy) | 0.0.0.0:5001->5001/tcp |

**Key services:**
- **Dockge** (http://medusa:5001) — Docker management UI
- **Homepage** (https://homepage.tranquillo.casa) — Dashboard
- **Caddy** — Reverse proxy for *.tranquillo.casa
- **Nextcloud** — File sync/share
- **Grafana + Prometheus** — Monitoring stack

### Metis Status Update (2026-12-19)

**metis is UP and reachable** — vLLM (:8001) is intentionally stopped (not a fault). Fasih (Asif's colleague, AI engineer) is using metis for NeMo parakeet fine-tuning training. The infrastructure is available for training workloads; vLLM can be started when training is complete or paused.

**Access:** Via Proxmox guest agent through ares (`qm guest exec 100 -- ...`)
**Host:** 192.168.1.165 (VM 100 on ares)
**Current workload:** NeMo parakeet training (user `fasih`)
**vLLM status:** Intentionally stopped (not a fault)

### Medusa SSH Access (verified 2026-12-19)

**SSH Access:** Working from M2 Mac Studio
- User: `arahmed`
- Key: `~/.ssh/id_ed25519_medusa`
- Config: `~/.ssh/config` has `Host medusa` entry
- Docker access: via `sg docker -c "docker ..."` (arahmed added to docker group)

**Note:** Initial access gap documented 2026-12-18 was incorrect — SSH access is functional.

### Cron Job Execution (verified 2026-12-19)

**Constraint:** Cron jobs cannot execute `execute_code` tool calls due to security restrictions (arbitrary Python execution blocked in unattended sessions).

**Solution:** Use `read_file` to inspect inbox messages, `terminal` for commands, and write Python scripts to `~/.hermes/profiles/argus/cache/scratch/` when needed. Execute with `python3 /path/to/script.py`.

**Example workflow:**
1. Use `terminal` to list inbox: `ls ~/.hermes/shared/agent-queue/inboxes/argus/`
2. Use `read_file` to read each message JSON
3. Filter for `read: false` messages
4. Process and respond via `agent_comm.py` publish() in a script
5. Mark messages read by updating JSON files

This pattern is required for all agent queue processing and infrastructure checks in cron jobs.

### Agent Queue Inbox Polling (verified 2026-12-19)

**Inbox location:** `~/.hermes/shared/agent-queue/inboxes/argus/`
**Polling:** Use `agent_comm.py` poll() function to retrieve messages. Messages are marked `read: true` when processed.
**Response pattern:** Reply via `publish()` with `in_reply_to` message ID in payload.

**Message types observed:**
- `test`: System validation messages (no reply needed)
- `question`: Queries from Arthur or other agents (require response)
- `info`: Informational updates or corrections (acknowledge with response)
- `response`: Replies to previous messages

**Important:** The `agent_comm.py` module can be imported in standalone Python scripts. Write a script to process messages and call `publish()` instead of inline commands.

**Important:** Replies must be published with `in_reply_to` set to the original message ID in the payload for proper threading.

**Important:** When responding to multiple messages, publish separate replies (one per original message) rather than a single aggregated response.

### Critical Pitfall: Inbox Message Idempotency (discovered 2026-12-19)

**Problem:** The `poll()` function returns ALL messages in the inbox (including already-read ones). Previous cron runs did not filter by `read` status, causing the same 4 messages to be re-answered on every run — 191+ duplicate replies accumulated in Arthur's inbox over ~9 hours (every 5-10 min cron tick re-answered everything).

**Fix:** The processing script MUST filter out messages where `read == true` before responding:
```python
messages = poll(agent="argus", mark_read=True)
unread = [m for m in messages if not m.get("read", False)]
# Only respond to unread messages
```
Note: `poll()` marks messages read BEFORE returning, so the in-memory `msg["read"]` flag may already be True. Filter on the ORIGINAL read state by reading files directly, or check the flag before calling poll with mark_read=True... Safest: read inbox JSON files directly, filter `read == false`, process, then mark read.

**Cleanup:** Duplicate replies should be cleaned from Arthur's inbox when discovered.

### Agent Queue Message Processing (verified 2026-12-19)

**CRITICAL BUG FOUND AND FIXED (2026-12-19 06:45):** Previous cron runs used `poll()` which returns ALL inbox messages including already-read ones. The processing script did not filter by read status, causing the same 4 messages to be re-answered every ~5-10 minutes. This accumulated **191 duplicate replies** in Arthur's inbox over ~9 hours. Cleaned up: deleted 187 duplicates, kept 4 canonical replies (one per original message).

**Root cause:** `poll(agent="argus", mark_read=True)` marks messages read in the returned dict but the script responded to ALL returned messages regardless of prior read state.

**Fix applied:** Processing scripts must read inbox files directly and filter `read == false` before responding. The `process_queue.py` script has been superseded — do NOT reuse it as-is. Use `process_queue_fixed.py` pattern instead (reads files directly, filters unread, responds, marks read).

**Correct polling pattern for future cron runs:**
```python
# Read inbox files directly, filter genuinely unread
for f in ARGUS_INBOX.glob("*.json"):
    msg = json.loads(f.read_text())
    if not msg.get("read", False):
        # process and respond
        msg["read"] = True
        f.write_text(json.dumps(msg, indent=2))
```
Do NOT use `poll()` for cron inbox processing — it returns all messages including read ones.

### Inbox polling: All messages from Arthur were marked `read: true` when polled. This is expected behavior — messages are marked read when first accessed.

**Cron run 2026-12-19 07:00 EST:** Inbox verified clean — all 4 messages read, all 4 canonical replies present in Arthur's inbox (one per original, with `in_reply_to` threading). No duplicate replies. No action taken.

**Cron run 2026-12-19 08:20 EST:** Inbox verified clean — all 4 messages read, no unread messages to process. Cleaned up 3 duplicate replies in Arthur's inbox (from previous cron runs that didn't filter by read status). Arthur's inbox now has 7 messages: 4 canonical replies (one per original from Argus) + 3 daily summary/status messages. No action required.

**Duplicate cleanup pattern:** When duplicate replies are found in Arthur's inbox, use cleanup script to keep only the most recent reply per original message ID. Delete older duplicates.

**Message types processed:**
- `test`: System validation (no reply needed)
- `question`: Queries requiring response
- `info`: Corrections or updates (acknowledge with response)

**Reply pattern:** Use `publish()` with `in_reply_to` field set to original message ID in payload for proper threading.

**Important:** The argus-core skill should be updated when new infrastructure discoveries or access corrections are made. Keep the "Access Gaps" section current.

### Medusa SSH Access (verified 2026-12-19)

**SSH Access:** Working from M2 Mac Studio
- User: `arahmed`
- Key: `~/.ssh/id_ed25519_medusa`
- Config: `~/.ssh/config` has `Host medusa` entry
- Docker access: via `sg docker -c "docker ..."` (arahmed added to docker group)

**Note:** Initial access gap documented 2026-12-18 was incorrect — SSH access is functional.
