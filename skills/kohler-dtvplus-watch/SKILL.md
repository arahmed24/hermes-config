---
name: kohler-dtvplus-watch
description: Use on Kohler DTV+ monitor wakes; skip phantom alarms.
version: "1.0.0"
author: arthur
license: MIT
---

# Kohler DTV+ 24/7 watch — interpreting monitor wakes

## When to Use
A wake/alert mentioning the Kohler DTV+ / K-99695-NA / `kohler_watch` monitor arrives — a `KOHLER|...` transition line, or an "unreachable" / fault / recovery / self-reboot event. Use it to decide: a real failure worth telling Asif, or a phantom blip to stay quiet on. **This is the TANKLESS HOT-WATER controller watch only.** The same DTV+ hardware also exposes the shower-status sensor that feeds the master-bath exhaust-fan automations — for bath-fan/humidity/"45m alert" work use `home-automation-ha` (Master bath section), not this skill.

Asif's tankless hot-water controller (Kohler DTV+, K-99695-NA) is in a **warranty battle**. A launchd monitor polls it and a ~2-min change-cron wakes the agent on state transitions (line format `KOHLER|<status>|<stable-or-clock>|<ip>|<transition>`). Most wakes are noise; the #1 trap is a **phantom "unreachable"** that is NOT a real drop.

## Episode log (warranty evidence — keep updating here, one line per episode)
- **2026-11-12/13:** drop 16:45:22 → revives 21:56:28 (real shower) & 23:02:03 → down since 23:31:50 (see classification section above).
- **2026-12-01 06:15:45 & 2026-12-02 06:15:39:** single-poll `UNREACHABLE streak=1 … timeout timed out` → `QUIET-RECOVERY down_min=0.0` 30-60 s later, ping clean, fatal/resettable 0/0. PHANTOM — but the blip lands in the same minute both days (~06:15), so suspect a nightly router/AP or scheduled-LAN event; check for a house-side 06:15 job if it keeps recurring.
- **2026-12-10 03:00:40 EST → (open at first alert 03:06):** first miss 03:00:40, `streak` 1→8 within 5 min, errno flips `51 Network is unreachable` → `64 Host is down`. REAL drop, verified from TWO vantage points: Mac `ping 10.0.10.166` = 100% loss and curl `--http0.9 /values.cgi` empty, AND the UXG gateway (`192.168.1.1`, paramiko per `unifi-network-ops`) pings/curls the same way while br10 neighbours answer → controller-side, not LAN/AP. Gateway ARP still shows `.166` REACHABLE but with a locally-administered MAC `42:23:51:4d:f3:5f` while the DHCP lease name `kohlerdtv` carries `00:14:6f:0f:46:36` → device's network stack partly alive, HTTP/control service dead (classic hang). WAN-block policy still present (firewall policy short_id 3, source `10.0.10.166`) → not the EOL update loop. Watch log: drop 03:00:40, `ALERT-SENT(drop)` 03:01:10.
- **2026-11-29 ~13:37 → 2026-11-30 07:49:32 EST** (down_min=1092 ≈ 18h12m, streak 1752; first half `Errno 64 Host is down`, last 2 polls `Errno 61 Connection refused`). First OK at 07:49:32: ip 10.0.10.166, device-time 11/30/2026 07:49 A (clock correct, NO factory reset), fatal/resettable 0/0, all 3 conns up, reboot=False. Clean recovery, device still OK at 07:52. Dated after the 11/28 WAN block — if the block was still in place at the time, this is a post-block hardware episode (stronger warranty evidence); verify the block before asserting it in an alert.

## 2026-11-28 status change: product DISCONTINUED — WAN blocked (LAN-only)

## 2026-11-28 status change: product DISCONTINUED — WAN blocked (LAN-only)
Kohler confirmed the K-99695-NA is **discontinued**, and the hang pattern is explained: the controller tries to fetch firmware updates that no longer exist. Kohler's official remediation = **block the WAN, keep the LAN**. Asif reconnected the Ethernet and **blocked internet access at the UniFi level** (2026-11-28). Verified healthy since: ticking device-time, fatal/resettable 0/0, all three conns up, 35/36 HA entities alive (only the old `automation.master_bath_exhaust_kohler_dtv_shower` variant still unavailable; the `_2` twin is on).
- The update-fetch loop is now eliminated as an explanation. **A drop that recurs WITH the WAN blocked is stronger hardware-failure evidence** for the warranty case (EOL loop ruled out) — flag that explicitly in the alert.
- If a drop/revive pattern resumes, FIRST verify the UniFi-level block is still in place (it may have been reverted); a device that can't reach the (defunct) update server should not be hanging from updates.
- Do NOT use `button.kohler_dtv_check_for_updates` to "fix" a hang — no update will ever exist.
- Pre-block log history (Nov 12–13 episode etc.) remains valid warranty evidence, now better explained: the device cannot gracefully handle the EOL of its own update channel.

## Device identity (prefer the stable name over the IP)
- **Address:** `10.0.10.166`. **Stable ID:** mDNS `kohlerdtv.tranquillo.casa` (resolves to 10.0.10.166).
- **`10.0.70.166` is WRONG/stale** (an old 8/22 root-cause note). It has **no route** from the Mac → `OSError [Errno 51] Network is unreachable`. It is NOT the device. Removed from the monitor 2026-10-20.
- The DTV+ speaks **HTTP/0.9**: `/values.cgi` returns a raw JSON body with **no status line/headers**. urllib throws `BadStatusLine`; use a raw socket or `curl --http0.9`.

## Files
- The `KOHLER|` clock field is **epoch-minutes of the parsed device time** (host-tz naive). Decode any value with `python3 -c "import datetime;print(datetime.datetime.fromtimestamp(V*60))"` — e.g. 24194380 = 2016-01-01 10:40 (factory reset), 29886382 = 2026-10-28 06:22. The monitor's reboot test extrapolates `prev_clock + elapsed` (±5 min tolerance), so a true reset/jump passes while per-minute ticking stays `stable`.
- Monitor: `~/.openclaw/workspace/tools/kohler/kohler_watch.py` — launchd, 30s poll. `HOSTS=("kohlerdtv.tranquillo.casa","10.0.10.166")`. Thresholds: `UNREACHABLE_ALERT=2` (2 consecutive misses = drop alert), `RECOVERY_MINUTES=5` (only announce recovery if down >5 min), `FAULT_ALERT=1` (one faulty poll = alert), 60-min alert cooldown. Sub-threshold misses log `QUIET-RECOVERY … no alert` and fire **no** wake.
- Watch log (warranty evidence): `~/.openclaw/workspace/data/kohler/kohler-watch.log` — `OK / UNREACHABLE / FAULT / QUIET-RECOVERY` lines at ~30s cadence.
- State: `~/.openclaw/workspace/data/kohler/kohler-state.json` — `status`, `last_ip`, `last_ok`, `unreach_streak`, `down_since`.

## Interpreting a wake — LIVE-CHECK FIRST, then classify

**Recovery episodes:** a recovery wake fires on the transition line (steady → `RECOVERED`). The 30-s poller's own `ALERT-SENT(recovery)` log entry and the 2-min monitor's `RECOVERED` line can be up to ~2 min apart (the 2-min monitor settles after its own consecutive-OK polls) — the first wake carrying the `RECOVERED` line is the one to alert; its next wake is the steady-line settle-revert → `NO_REPLY`.

Never assert a drop from the transition string alone (stale IP / rot is the #1 false-alarm source). Verify, then classify:
1. `ping -c 3 10.0.10.166` (0% loss = up) and read `kohler-state.json` (`status`, `last_ok`, `unreach_streak`).
2. Read the **log tail**: what was the streak, and did it self-heal (`QUIET-RECOVERY` / next line back to `OK`)?
3. **Second vantage point when the Mac says DOWN.** Verify from the UXG gateway (paramiko → `192.168.1.1`): `ping -c3 10.0.10.166`, `curl -s --http0.9 --max-time 8 http://10.0.10.166/values.cgi`, `ip -4 neigh show to 10.0.10.166`, `grep 10.0.10.166 /data/udapi-config/dnsmasq.lease`, and the same grep against `/data/udapi-config/udapi-net-cfg-*.json` to confirm the WAN block policy still exists. Down from the gateway too = real drop; only-from-the-Mac = Mac-side/LAN artifact, do not alert. **Do NOT judge by a same-subnet peer sweep from the Wi-Fi Mac** — idle Wi-Fi clients simply don't answer pings, so `10.0.10.0/24` looks half-dead even when it's healthy; the gateway's own view is authoritative.

Classification (reply per the cron prompt's transition rules):
- **ok → unreachable, `streak=1` + self-healed (QUIET-RECOVERY) + ping clean** = **PHANTOM BLIP** (transient one-poll HTTP miss / stale-IP artifact). Device is fine. Do **NOT** fire a "Kohler dropped / failing pattern recursing" alarm — it misleads Asif and pollutes warranty evidence. Reply `NO_REPLY`, or a one-line "it's fine" if you also fixed a root cause.
- **ok → unreachable, growing `streak≥2` / no recovery / ping fails** = **real drop-off** — the recurring failing-controller pattern. Short alert; cite the watch log as warranty evidence. **Since 2026-11-28 the WAN is blocked (product discontinued):** first confirm the block is still in place; if it is, a recurrence is hardware evidence, not update-loop noise (see the status-change section above).
- **ok → fault** (`valve1/valve2_ErrorFatal` or `_ErrorResettable` nonzero) = the **hardware fault Kohler needs to see**. Short alert quoting the flag values + log timestamps.
- **RECOVERED (~N min down)** = back after ~N min → short recovery note. EXCEPT: if the prior episode was a phantom blip (single-poll miss, watch log shows `QUIET-RECOVERY down_min≈0`), the RECOVERED line is a phantom recovery too — the 30-s watch log is the arbiter; `down_min≈0` → `NO_REPLY`.
- **SELF-REBOOT** (device clock step-back / IP jump / fault auto-cleared) = one more entry in the failure log. If it fires shortly after a long-outage RECOVERED and the watch log shows the device-time was FACTORY-RESET at the first OK poll (e.g. `1/1/2016`), the reboot/power-cycle happened DURING the outage (a plain network drop does not reset the RTC) — the alert is the clock correcting itself later, not a fresh power event. Frame the alert accordingly.
- **Partial revivals inside a long down episode:** a hard-down device (all kohler* HA entities unavailable) can revive in 10-30 min windows and die again — the 30s log shows them as RECOVERY (down_min≥5) → DROP pairs, and the HA shower/valve entities report REAL data during the windows. 2026-11-12/13 episode: drop 16:45:22 EST → REVIVED 21:56:28 (down_min=311, OK to ~22:06) during which `binary_sensor.kohler_shower_status` reported a REAL shower (bath TH RH 48→90% in ~1 min, held ~90% for 2h, exhaust fan ran to 03:29 EST) → DIED MID-SHOWER 22:38:53 (RH still ~90%) → REVIVED 23:02:03 (down_min=23, OK to 23:30:18) → down since 23:31:50 (streak 739 at 07:11:52). Classifying the revival windows as phantoms is WRONG — a RECOVERY with down_min≥5 is a real revival. To decide whether a shower_status `on` burst during a revival is a real shower or a controller ghost, corroborate with the bath TH history: `GET /api/history/period?filter_entity_id=sensor.master_bathroom_temp_and_humidity_humidity` around the burst (45→90% jump in 1-5 min = real shower, see home-automation-ha's shower signature; flat RH = ghost). Every revive-then-die pair in one day is one more warranty line — quote the transition timestamps, not the streak count alone.
- **Settle-run rule:** if the previous line was a transition line and the current line is the steady `no-transition` line, the episode was already alerted in the prior wake → `NO_REPLY` (check the last 'Kohler DTV+ 24/7 watcher' assistant message in `~/.hermes/state.db` if unsure — working query: `sqlite3 ~/.hermes/state.db "SELECT m.timestamp, m.active, substr(m.content,1,400) FROM messages m JOIN sessions s ON m.session_id=s.id WHERE s.source='cron' AND s.title LIKE '%ohler%' AND m.role='assistant' ORDER BY m.timestamp DESC LIMIT 6;"`; cron session titles are `Kohler DTV+ 24/7 watcher · <date <time>>`, and the session's final active assistant message is the delivered alert).

## Note on the false-alarm source (fixed 2026-10-20, completed 2026-10-23)
The change-cron wakes on ANY change to the `KOHLER|` line, which is more sensitive than `kohler_watch.py`'s own thresholds — so single-poll blips the poller already suppressed as `QUIET-RECOVERY` still woke the agent. A documented-stale `10.0.70.166` in the fallback list made those blips look alarming (`Errno 51` OSError, no route from the Mac).

There are TWO scripts, and the 2026-10-20 fix initially only landed in one:
- `~/.openclaw/workspace/tools/kohler/kohler_watch.py` — launchd, 30 s poll, the fine-grained source of truth (the watch log). Fixed 2026-10-20.
- `~/.hermes/scripts/kohler_monitor.py` — the 2-min cron `--monitor-script` (state: `~/.hermes/scripts/data/kohler-monitor-state.json`). Still carried `10.0.70.166` in `HOSTS` and fired a phantom STATE-CHANGE on 2026-10-23 07:15; removed 2026-10-23.

If a wake's line ever again names `10.0.70.166`, the fix was reverted or a third copy exists — re-grep `~/.hermes/scripts` and `~/.openclaw/workspace/tools` before alerting. An occasional real transient one-poll miss can still occur (e.g. flaky LAN) — treat it as a phantom per the rules above, not a drop. If you fix a root cause during a phantom blip, also run the monitor once manually so its state file settles to `ok` and the next cron run prints the steady line (clean settle-wake → `NO_REPLY`).
