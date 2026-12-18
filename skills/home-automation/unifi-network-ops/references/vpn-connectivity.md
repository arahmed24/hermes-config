# VPN Connectivity Diagnosis (wsopenvpn on UXG)

Class: "user X can't connect / keeps dropping / why did it just start working" for the home OpenVPN (and generally WAN-path) issues. SKILL.md has access + standing rules; this is the procedure.

## 1. Paramiko access (works; web SSO does not)
```python
import json, paramiko
c = json.load(open('/Users/openclaw/.openclaw/secrets/unifi-cred.json'))
s = paramiko.SSHClient(); s.set_missing_host_key_policy(paramiko.AutoAddPolicy())
s.connect('192.168.1.1', username=c['username'], password=c['password'], timeout=8, look_for_keys=False, allow_agent=False)
```

## 2. Is the user actually connected right now?
`cat /etc/openvpn/openvpn-peer-N/peer.status | grep CLIENT_LIST` → username + real IP + connected-since. If the complaining user is absent, their client UI is lying (or they're on a different server/tunnel — ask which app, or check the WireGuard `wg show` for wgsrv1).

## 3. History: pair sessions, find the pattern
Grep both log files for `EVT_VPN_Client(Connected|Disconnected)`; per (user, source-IP) pair each Connected with the next Disconnected → duration.
Interpretation:
- Most sessions <60s, repeated, in a time-of-day band (e.g. 09:00–11:00 local) → flapping client; usually mobile/CGNAT path or carrier lease churn. Morning band + WAN-IP flips in the same window = carrier re-seat killing the path.
- Sessions <2s, repeated → TCP torn mid-handshake (or auth failing); check for PAM/auth errors in journalctl around the same timestamp.
- Multi-hour sessions with isolated resets → path hiccups, not a structural problem.

## 4. Source-IP rotation analysis
Group events per user by source IP and day. Hopping across distinct carrier ranges day-to-day (US: 98.246.x Verizon CGNAT, 208.83.x/74.253.x AT&T, 47.45.x/107.x/209.x Comcast, 166.199.x T-Mobile; reverse-DNS on the box or dig -x to confirm) → the user is a phone behind CGNAT. Recommendation: UDP or WireGuard instead of TCP, and disable phone battery-optimization/Doze for the VPN app.

## 5. The DNS vs WAN-IP check (most common "works without any change" cause)
- `dig @1.1.1.1 <domain>` from anywhere → the record remote clients resolve. TTL matters: short TTL (≤180s) = record is maintained deliberately (manually or by an updater); long TTL = changes take days to propagate.
- `ip -4 addr show` on the box → current WAN IP(s). Compare. Also `grep -h dhcp-client /var/log/messages*` to see how many distinct IPs the carrier has handed out and how often.
- If record ≠ live IP: the connection is dead for everyone using that hostname until the record catches up; the carrier flipping back, or a manual record edit, makes it "just start working" with zero visible change. That is the answer to "why did it start working" — and it WILL break again on the next flip. Durable fixes: (a) request a static IP from the carrier, or (b) a small cron (on the box or M2) that updates the registrar A record via API when the WAN IP changes (Namecheap DNS API for tranquillo.casa — need the API key; record TTL is already 180s so propagation is fast). No auto-updater exists on medusa/UXG/M2 as of the last check.

## 6. .ovpn review checklist (when the user sends their profile)
- `remote` — hostname or IP? Hostname → run step 5.
- `proto` — tcp vs udp. TCP through CGNAT is the fragile one; UDP (or WG) recommended for phone users.
- `resolv-retry infinite` — client retries DNS forever; makes failures look intermittent and self-healing.
- `reneg-sec 0` — key rotation OFF; not a drop cause, flag it, recommend 3600+.
- `auth`/`cipher` — SHA1 + AES-256-CBC = legacy; server prefers AES-256-GCM (produces keysize/link-mtu warnings in server log).
- `pull-filter ignore "redirect-gateway"` + explicit `route` lines = split-tunnel; check the routed subnets actually cover what the user needs (e.g. only 192.168.1.0/24 excludes the 10.x VLANs).
- Comments / key-direction / non-standard layout → hand-crafted profile, not UniFi-exported; don't assume it matches other users' profiles.

## Root-cause table
| Symptom | Cause | Fix |
|---|---|---|
| Drops in a morning band for ALL hostname-based users; self-heals | Carrier flips WAN IP; single A record lags | Static IP or IP→A-record auto-updater |
| One user flapping 3–60s sessions, source IP = rotating CGNAT | Phone behind carrier CGNAT, TCP path churn | UDP/WG profile; disable battery optimization on device |
| One user flapping, stable single public IP | Client-side: phone sleep/Doze, app killed | Keep app alive; test Wi-Fi vs LTE to isolate |
| Resets from big-corp IPs, malformed-packet log lines | External scanner on public :1194 | None — expected noise |
| Multi-hour sessions, rare clean resets | Normal path hiccup; client auto-reconnects | None |
