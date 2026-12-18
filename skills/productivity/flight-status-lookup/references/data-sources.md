# Live flight status — source reliability

Tested with plain `curl` + a desktop User-Agent, no cookies, no JS.

| Source | Result |
|---|---|
| `flightstats.com/v2/api-next/flight-tracker/<CC>/<num>/<Y>/<M>/<D>` | **Works.** 200, ~16 KB JSON, full departure + arrival blocks, gates, terminal, baggage, scheduled vs estimated. |
| `flightaware.com/live/flight/<ICAO><num>` | Returns ~500 KB of HTML but the flight data is not in the parseable text layer. Adds latency for nothing. |
| `flightradar24.com/data/flights/<num>` | ~5 KB JS shell. |
| `us.trip.com/flights/status-<num>/` | Bot challenge page ("Challenge Validation"). |
| `airportia.com/flights/<num>/...` | 403. |

## Extraction helper

Strip the chrome before reading anything else:

```python
import re
h = open(path, encoding='utf-8', errors='ignore').read()
t = re.sub(r'<script[^>]*>.*?</script>', ' ', h, flags=re.DOTALL)
t = re.sub(r'<style[^>]*>.*?</style>', ' ', t, flags=re.DOTALL)
t = re.sub(r'<[^>]+>', ' ', t)
t = re.sub(r'\s+', ' ', t)
```

That regex pass is only a fallback — prefer the JSON endpoint, which needs no scrubbing at all.
