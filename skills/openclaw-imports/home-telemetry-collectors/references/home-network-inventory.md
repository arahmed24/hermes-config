# Home network inventory & PVE record (203 S. Euclid Ave)

## Canonical inventory file
`~/.openclaw/workspace/memory/2026-08-19-network-inventory.md` — built 2026-08-19 from SSH into the router **UXG Fiber 192.168.1.1** (`arahmed`; creds in `~/.openclaw/secrets/unifi-cred.json`; note SSH works but UniFi web SSO rejects the same password, and there is no PVE-adjacent API alternative for leases). VLANs: br0=192.168.1.x (Default), br10=10.0.10.x (SAFE), br50=10.0.50.x (SRV), br70=10.0.70.x (IOT), br80=10.0.80.x (CAM). The file holds the full lease table plus access-status notes — read it before answering "what is host X" and update it when the topology changes.

## Handling corrections to the inventory (Asif-confirmed facts)
When the user states a correction (IP / hostname / what a machine is), do all three, in order:
1. **Verify live if cheap**: `ping -c2 <ip>` (up/down + RTT). mDNS (`name.local`) resolution from this Mac is flaky (some names resolve, most time out) — a negative mDNS result proves nothing. SSH BatchMode into home VMs is usually rejected (no key trust) — don't retry loops.
2. **Patch the canonical inventory IN PLACE** — annotate the row with the corrected fact and a marker like `(Asif-confirmed <date>)`. The file is a dated snapshot but the file itself already carries correction annotations (the metis/.165 row precedent) — do NOT rewrite history and do NOT leave the stale guess unmarked.
3. **Patch injected memory** if it encodes the same fact (PVE topology line, host maps). Memory budget is tight — patch, don't add.

## Pitfalls
- **OUI misread = mislabeled VMs.** The 8/19 dump labeled `2202pathrep` (.98), `2202tgps` (.102), `2203gcp` (.106) as "TP-Link" purely from OUI bc:24:11. Asif corrected (2026-10-11): **2202tgps = 192.168.1.102 is a Proxmox VM on PVE host ws2202** — bc:24:11 is the VM's MAC, not a TP-Link device. `.98` and `.106` are uncorrected but suspect the same way. Rule: an OUI-based brand guess in the inventory is a guess; never restate it as fact — verify (lshw/SSH) or mark "?".
- **`ws2204` (192.168.1.108) and `2203gcp` (192.168.1.106)** are a separate sibling family; don't conflate them with the 2202 pair.

## PVE topology (keep in sync with the memory PVE line)
`~/.openclaw/workspace/tools/pve/pve.py` — PVE API client, token auth; per-host cred files `workspace/secrets/proxmox-<node>` (`user=` / `host=<ip:port>` / `token=`), default node `hestia`, second arg to vms/vm commands targets other nodes.
- **hestia** = 192.168.1.211 (Lenovo SE350, PVE9/Debian13; also the ~250W-floor "generator power battery" Emporia mystery, solved 8/19). Runs VM 101 = Home Assistant, VMs 100/102 = UnifiServer (stopped). Storage: NFS `proxmox`, cifs `homedata-backup`, `proxmoxbackups`.
- **ares** = 192.168.1.160 (AMD TRX40 Threadripper 3960X, 256GB, 2× RTX 3090). Runs VM **metis** = 192.168.1.165 (vLLM serving Qwen 3.8 27B tp2, ~66 tok/s). Verified 200 on /nodes via token.
- **athena** = 10.0.50.100 (SRV VLAN, Lenovo 10GbE; FQDN athena.tranquillo.casa has no DNS from this Mac — use IP). Runs thunder (.110) and medusa (10.0.50.120, the *.tranquillo.casa Caddy host).
- **ws2202** = 4th PVE host; host IP unknown to me; runs VM **2202tgps** = 192.168.1.102. **No API token yet** — if Asif wants it managed, ask for the host IP + a `hermes` token, then add `secrets/proxmox-ws2202`.

## Router access
UXG Fiber 192.168.1.1, Debian 11 + UniFi OS: SSH `arahmed` works (lease file `/run/dnsmasq.lease`); UniFi Cloud Key is 192.168.1.21 and its web SSO rejects arahmed's password — the SSH-into-router route is the working data path, not the Cloud Key API.
