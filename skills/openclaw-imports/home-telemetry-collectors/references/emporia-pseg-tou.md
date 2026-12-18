# Emporia cloud AppAPI (WAT001 submeter) + PSEG RS3P TOU

Cloud-query path for the WAT001 submeter, plus the house utility rate structure. Use when asked for monthly kWh of a specific circuit (EV, lab, water heater) or for cost/TOU questions.

## Cloud AppAPI via pyemvue (separate from the Cognito collector path)

- Local extracted copy: `~/.hermes/cache/scratch/pyemvue/` (24h idle-prune — if gone, `/usr/bin/python3 -m pip download pyemvue --no-deps -d <scratch>` and unzip; Python 3.9 system python works, ignore the boto3 deprecation warning).
- Login creds = the HA `emporia_vue` config entry (email + password). They live in an scp'd `core.config_entries` (e.g. `config_entries_nov4.json` in scratch); if missing, re-scp from hestia `/homeassistant/.storage/core.config_entries`. Parse `data.email` / `data.password`; NEVER print them.
- Pattern:
  ```python
  vue.login(username=email, password=password)
  u = vue.get_device_list_usage(deviceGids=[626938], instant=dt, scale='1MON', unit='KilowattHours')
  dev = list(u.values())[0]; kWh = vars(dev.channels['5'])['usage']
  ```
- `instant` must be a UTC datetime; the response's `usage` is the energy (kWh) for that scale window per channel.
- **Window semantics (the trap):** `1MON` = last 1 month *ending at* `instant` → exact calendar month X = `instant` at 00:01 UTC of the first day of X+1 (Oct 2026 = `2026-11-01T00:01:00Z`). `1D` = calendar day *containing* `instant`. `getChartUsage` = sub-daily but can 400/404 while usage works (independently gated); when down, fall back to bill + daily totals.

## WAT001 (gid 626938) channel map (16-circuit submeter)

1 Living-Room AC · 2 Guest/Office AC · 3 Master/2nd-floor AC · 4 Attic AC · **5 EV Charger** · 6 Living-Room air handler · 7 Guest/Office air handler · 8 Office · 9 Microwave · 10 Office outlets · **11 "generator power battery" = lab server rack (~60% of house floor load)** · 12 Main water heater · 13 Navien water heater · 14 (unassigned) · 15 Mudroom/Garage · 16 Guest sitting room · Balance = submeter total. (The Vue Monitor "Main Panel" the collector uses is a different device; its Branch_5 is the same EV.)

## PSEG RS3P — Residential Time of Use, 3 periods

Account 7477308402 (Daiane, 203 S Euclid), meter 302434851. Rates below are from the bill for the Oct 3–Nov 2 cycle (BPU changes effective Oct 1 2026). **PSEG revises rates a few times a year — re-read the latest bill (user sends PDFs; extract with read_file) before quoting numbers.**

| period | window (EST) | all-in (supply+delivery) |
|---|---|---|
| Off-peak | 00:00–06:00 every day | 10.2¢/kWh |
| Mid-peak | Mon–Fri 06:00–16:00 & 21:00–24:00; Sat–Sun 06:00–24:00 | 26.0¢/kWh |
| On-peak | Mon–Fri 16:00–21:00 | 38.3¢/kWh |

- Oct 3–Nov 2: 1,640 kWh (210 on / 895 mid / 535 off), $373.68 total, $12.05/day.
- **Optimization rules for this plan:** (1) The ONLY cheap window is 00:00–06:00 — mid-peak ≈ on-peak, so "daytime is cheap" is FALSE here. (2) Heavy loads (EV, dryer, cooking) → 00:00–06:00, or at minimum after 21:00 (saves 12¢/kWh vs 16–21). (3) S2000 pair + AC180 already charge 00:00–06:00 (HA TOU automations) = exactly off-peak — no change needed. (4) Inversion: stored *solar* is worth MORE used in the day/evening (offsets 26–38¢) than at night (10.2¢) — don't run batteries as a "night battery" on this plan; the only profitable grid arbitrage is off-peak charge (what the S2000s already do). (5) Export/net-metering credit is a separate, lower tariff than the price-to-compare (~16.7¢/kWh, for supply shopping only) — verify before assuming an export value.

## EV (Model Y, circuit = ch5)

- Charging is overnight: sessions complete by early morning (circuit idle by ~07:40 observed); event-based 4–6×/month with flat-zero days between; 10–48 kWh per charge (avg ~26).
- Monthly usage (WAT001 ch5): ~405 kWh in travel-heavy months (Aug/Sep), ~200 in lighter months (Oct). Range conversion: LR ≈ 30 kWh/100 mi (28 summer / 33–35 winter); RWD ≈ 21–24. Cost at all-off-peak ≈ 3.4¢/mile.
- If a session bleeds past 06:00 it costs 26¢ instead of 10.2¢ (2.5×) — that's the failure mode to check in the Tesla app (schedule start 00:00 / end by 06:00 or scheduled departure ~07–08).
