# Satellite / Aerial Imagery of an Address (no API key)

Esri World Imagery (Maxar-derived; ~30cm/px native in US residential). Use for roof inspection, shading assessment, property layout.

## Procedure

1. **Geocode** with Nominatim (User-Agent header required; 1 req/s):
   `curl -s -A "agent/1.0" "https://nominatim.openstreetmap.org/search?q=<street>+<city>+<state>+<zip>&format=json"`
   Take `lat`, `lon`, and `boundingbox`.
2. **Fetch via the export service** (not the tile endpoint — see Pitfalls):
   `curl -s -o out.png "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/export?bbox=MINLON,MINLAT,MAXLON,MAXLAT&bboxSR=4326&imageSR=4326&size=W,H&format=png8&f=image"`
   - **Size must respect the native pixel density of the area: ~3–4 px/m in US residential.** 250m bbox → 1024px works; 85m bbox → ~256–320px; 43m → ~140px.
   - `Error: bytes` HTML response = requested density exceeds the source pyramid — not a rate limit or bbox error. Lower px/m and retry.
3. **Roof-level detail:** fetch a 40–50m bbox at ~3 px/m, then upscale: PIL `LANCZOS` 4–5×, Contrast 1.1–1.15, Sharpness ~1.4, save JPEG. Effective ~8–10cm/px resolves roof planes, ridges, footprints, trees; shingle texture and rooftop equipment do not.
4. **Analyze** with `vision_analyze` on a JPEG ≤ ~768px (larger inputs time out; downscale with `sips -s format jpeg -s formatOptions 85 -Z 768 in.png --out out.jpg`).

## Pitfalls

- **Nominatim house points land at the entrance/lawn, not the roof center.** If the building isn’t where expected in the crop, shift the bbox center ~15–20m toward it and re-export; the geocode’s `boundingbox` hints the direction.
- **Tile endpoint placeholders:** `.../World_Imagery/MapServer/tile/{z}/{y}/{x}` at z19–21 in the US often returns a JPEG containing a gray “Map data not yet available” placeholder. Check magic bytes (`89 50 4E 47` or `FF D8`) and detect placeholders (near-uniform gray, stdev < ~10) before stitching. Esri tiles arrive as **JPEG**, not PNG.
- **OSM API returns XML, not JSON** (`api.openstreetmap.org/api/0.6/way/<id>` — parse with ElementTree); a Nominatim way ID may be a street segment (check tags: `highway=residential` ≠ building) — sanity-check geometry against a ~10–15m house scale.
- **Overpass public mirrors are frequently 502 “at capacity”** — treat building footprints as nice-to-have; never block the imagery workflow on them.
- Web Mercator tile math: `x = (lon+180)/360 × 2^z`; `y = (1 − ln(tan(φ)+sec(φ))/π)/2 × 2^z` (φ in radians).
