---
name: blocked-page-recovery
description: "Use when a fetch fails: 403/429, paywall, WAF, bot wall."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Research, Archives, Wayback, Paywall, WAF, Fallback]
    related_skills: [grounded-citations]
---

# Blocked-Page Recovery

When a page won't fetch — 403/429, Cloudflare "Just a moment...", a paywall,
or a bot-detection interstitial — don't give up and don't loop on the same
URL. Third-party services often hold a **copy** of the page. Work down this
ladder, cheapest first.

## The ladder

```
1. Wayback Machine  — archive.org "available" API  (snapshot + timestamp)
2. archive.today    — domain rotation: archive.ph → .md → .li → .is
3. Jina Reader      — only if JINA_API_KEY is set  (live server-side render)
4. API-first pivot  — look for /api/, /graphql, .json, or RSS on the same host
4b. Alt-source pivot — for articles/news: search the topic, fetch OTHER outlets
5. Real browser     — browser tool as the last, most expensive resort
```

Run it in one shot with the bundled script:

```bash
python3 scripts/recover_page.py "https://example.com/blocked-article" --json
```

The script tries each route in order, validates every body (see "Fake
successes" below), and prints the first genuine hit with its provenance.

## Provenance discipline (non-negotiable)

Every recovered copy carries a provenance you MUST preserve when citing:

| Route | Provenance | How to cite |
|-------|-----------|-------------|
| Wayback / archive.today | `snapshot` | Cite WITH the snapshot date: "as archived 2026-08-06". Never present a snapshot as the live page — it may be stale. |
| Jina Reader | `live` | Server-side re-render of the live page; cite normally. |
| Live fetch / browser | `live` | Cite normally. |
| 4b alternate outlet | `live` (mirror) | Cite the outlet you actually read and note it covers the original article; never present one outlet's framing as the blocked article's. |

If the user needs *current* data (prices, availability, breaking news), a
snapshot is context, not an answer — say so explicitly and note its age.

## Manual routes

### 1. Wayback Machine (best provenance, try first)

```bash
# Discovery: returns closest snapshot URL + timestamp as JSON
curl -sL "https://archive.org/wayback/available?url={URL}"
# Then fetch archived_snapshots.closest.url
```

For enumerating many snapshots (or recovering deleted pages), the CDX index:

```bash
curl -sL "https://web.archive.org/cdx/search/cdx?url={URL}&output=json&limit=10"
```

CDX intermittently returns 503 under load — if it does, fall back to the
`available` API; don't retry-hammer it.

Works for: any publicly crawled URL. Fails for: robots-blocked sites,
never-crawled URLs, JS-only SPAs (snapshots don't render).

### 2. archive.today (paywalls, deleted content)

User-submitted archives — often has paywalled news articles Wayback lacks.
Rate-limits aggressively (429) and rotates domains, so iterate:

```bash
for d in archive.ph archive.md archive.li archive.is; do
  curl -sL --max-time 20 "https://$d/newest/{URL}" -o /tmp/page.html \
    -w "%{http_code}" && break
done
```

**Validate the body, not the status code** — a 429 still ships several KB of
rate-limit HTML that looks like a success to a size check alone.

### 3. Jina Reader (requires JINA_API_KEY)

`r.jina.ai` re-renders the live page in a real browser server-side and
returns markdown. Anonymous access is dead (401 → Turnstile); a key is
required:

```bash
curl -s -H "Authorization: Bearer $JINA_API_KEY" "https://r.jina.ai/{URL}"
```

Handles JS SPAs that archives can't. Skip this route entirely when the env
var is unset.

### 4. API-first pivot

WAFs protect the HTML surface far more aggressively than the data endpoints
behind it. After 2-3 blocked attempts on a site, stop fighting the HTML and
look for:

- `/api/...`, `/graphql`, or `.json` variants of the page URL
- An RSS/Atom feed (`/feed`, `/rss`, `<link rel="alternate">` in any copy
  you did recover)
- A sitemap (`/sitemap.xml`) revealing canonical URLs that may not be gated

### 4b. Alternative-source pivot (for articles and news)

If the blocked page is an **article or news post** — especially on aggregator/news domains (marktechpost.com's Cloudflare challenge covers ALL paths including the `/wp-json` REST API, so skip the API pivot there entirely) — the same story usually appears at several other outlets, and a same-day article often has no archive copy at all. Don't keep fighting the same host and don't jump straight to a headless browser: query SearXNG with the title/topic keywords, then plain-curl 2-3 of the alternate outlets (most are not WAF-gated; validate each body like any other route). Verify each alternate's subject matches the original URL before citing, and cite the outlet you actually read — never present one outlet's framing as the blocked article's.

**Syndication mirrors carry the FULL text of paywalled local/newspaper columns.** Aggregators (e.g. NewsBreak's `<outlet>-<id>` pages) republish editorial/opinion pieces verbatim with no paywall — for a paywalled editorial this is the fastest full-text route and should be tried before archives. Extraction recipe: plain-curl the mirror with a browser UA → collect `<p>` blocks with a regex (`re.findall(r'<p[^>]*>(.*?)</p>', html, re.DOTALL)`), strip tags, keep blocks over ~40 chars. Mirror bodies are usually JS-hydrated, so `articleBody` JSON-LD and `__NEXT_DATA__` are often absent — the paragraph regex is what actually works.

### 4c. Analyst/research reports: secondary-citation pivot

Subscription research reports (analyst-firm documents and similar) are not news: there is usually no syndication mirror, and title + `filetype:pdf` / document-ID searches rarely surface a copy. Don't loop on near-identical search variants. Instead:

1. Get the report's public abstract snippet first (title search) — it gives you the exact wording to hunt for.
2. Search a distinctive exact phrase or statistic fragment from that snippet in quotes. Vendor press releases and partner pages commonly quote the headline finding verbatim, with attribution to the report.
3. Curl one or two quoting pages and extract only the `<p>` blocks containing the report's name / key statistic (same paragraph-regex recipe as above). Cite the quoting outlet and note it is quoting the report — never present a quoted fragment as the report's own text or as a free copy of the document.
4. Stop condition: no Wayback snapshot + archive.today CAPTCHA interstitial + no mirror from the title/PDF/ID searches means there is no free copy to recover. Report that plainly, summarize only what the secondary sources actually quote (labelled as such), and point to the legitimate access route. Searching harder does not create a copy that is not there.

## Paywalled pages: read the metadata first

Before spending any ladder rung, curl the original URL once and read its JSON-LD (`"@type":"NewsArticle"` block): headline, author, `datePublished`, and especially `isAccessibleForFree: false` (confirms a hard paywall) plus the paywall vendor (`piano`, `pgvars`, metering vars). This tells you (a) exactly what you're missing, (b) whether the piece is opinion/editorial — which syndication mirrors carry — or local reporting, which they often don't, and (c) the precise headline string to search for in the 4b pivot. One curl, no ladder cost.

## Fake successes — routes that LIE

These return HTTP 200 with a plausible body that is NOT the page. The script
rejects them automatically; reject them manually too:

- **Google Cache is dead** (since mid-2024). `webcache.googleusercontent.com`
  returns 200 + tens of KB, but it's a Google Search interstitial with a JS
  redirect, not a cache. Never use it.
- **AMP caches** (`*.cdn.ampproject.org`) mostly return a ~300-byte
  `<title>Redirecting</title>` meta-refresh stub pointing back at the
  original (blocked) URL. Treating that as success creates a fetch loop.
- **Rate-limit bodies**: archive.today 429 pages are multi-KB HTML. Check for
  the target's actual content (title words, expected strings), not just size.
- **archive.today CAPTCHA interstitials**: all four archive domains can return a
  uniform ~59 KB body that is a Cloudflare "One more step" reCAPTCHA challenge —
  identical byte size across domains is the tell. Reject it as a route failure
  (don't retry the rotation) and move to 4b.

Detection heuristics the script applies: body under a per-route byte floor;
meta-refresh/JS-redirect stubs whose target is the original host; interstitial
titles ("Just a moment", "Redirecting", "Google Search", "Attention Required").

## Proxy relays: don't

Generic "web proxy" relays are man-in-the-middle by construction. Never send
cookies or Authorization headers through one, and don't use them for anything
the user will rely on — provenance is unverifiable. Prefer archives, which at
least timestamp their copies.
