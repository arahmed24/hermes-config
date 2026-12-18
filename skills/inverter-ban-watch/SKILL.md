---
name: inverter-ban-watch
description: Use for inverter-ban watch CN quotes (Tencent API).
---

# Inverter-Ban Market Watch

Supporting the `inverter_monitor.py` cron (weekdays 08:00, state at ~/.hermes/scripts/data/inverter-monitor-state.json).

## CN inverter stock quotes (keyless, real data)

`websearch.sh` returns junk for CN/US ticker queries (corporate homepages, unrelated forums) — do NOT use it for prices. Use Tencent's keyless quote API via curl instead:

```
curl -s "https://qt.gtimg.cn/q=sz300274,sh688390,sh605117" | iconv -f GBK -t UTF-8
```

- Field layout: `market~name~code~last~prev_close~open~...~timestamp~change~change%~high~low~...~CNY~...`
- Timestamp field `YYYYMMDDHHMMSS` of 16:14 (after the 15:00 CN close) = the day's close.

## Ticker codes (verified 2026-11-30)

- Sungrow (阳光电源) = **sz300274** (ChiNext)
- Growatt (固德威) = **sh688390** (STAR)
- Deye (德业股份) = **sh605117** (Shanghai main board). ⚠️ NOT 301138 — that code is 华研精机 (machine tools), a different company entirely.

## US names

The monitor's stockanalysis.com API is the canonical source (works from this host with its UA). A plain `curl` to the same endpoint hits a Cloudflare challenge — do not re-verify with raw curl; trust the monitor diff. SEDG/ENPH prices in the 2026 ban scenario are low-$20s — that is the live data, not a data error.

## Reporting

Only report when: ±5% move (vs previous snapshot) in ENPH or SEDG, an earnings/press event, or a NEW FCC news item (host+title not in previous snapshot). Otherwise NO_REPLY.
