---
name: local-weather
description: "Use for weather, Westfield NJ via Open-Meteo, °F."
---

# Local weather for Asif (Westfield, NJ)

One unauthenticated curl, no API key:

```bash
curl -s "https://api.open-meteo.com/v1/forecast?latitude=40.649&longitude=-74.344&current=temperature_2m,apparent_temperature,relative_humidity_2m,precipitation,weather_code,wind_speed_10m&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max&timezone=America/New_York&forecast_days=1"
```

Rules:
- **Location:** default to Westfield NJ (40.649, -74.344). Never NYC — that's the standing preference; only swap if he names a place.
- **Units:** US user — convert API output (°C, km/h, mm) to °F, mph, and inches before reporting.
- **Format:** one short paragraph — now (temp, sky, humidity, wind), the day's high/low, dry vs rain. No tables. Offer tomorrow's forecast as a follow-up, don't dump it unasked.
- **WMO codes:** 0 clear, 1/2 partly cloudy, 3 overcast, 45/48 fog, 51–55 drizzle, 61–65 rain (63 moderate, 65 heavy), 66/67 freezing rain, 71–75 snow, 80–82 showers, 85/86 snow showers, 95–99 thunderstorm.
