---
name: "check-domain-availability"
description: "Check domain name availability (registered vs available) via whois, dig, and RDAP before buying or naming a brand."
---

# Check Domain Availability

Classify candidate domain names as taken or available using DNS, whois, and RDAP.

## Procedure

1. List candidate domains explicitly (base name × TLDs). Confirm the full list before querying.
2. Fast pre-filter: `dig +short A <domain>` for each domain. A non-empty A record means taken (live site) — mark it and skip further checks.
3. For domains with no DNS, query RDAP: `curl -sL --max-time 15 https://rdap.org/domain/<domain> -o /tmp/rdap_<domain>.json`. Always use `-L`: rdap.org redirects to the registry endpoint, and without it the body is empty.
4. Verify the response file is non-empty before classifying. An empty or missing body is inconclusive — retry the same source at most once, then move to the next source (whois per step 6, then registrar check per step 8); never classify it as registered.
5. Classify from the JSON:
   - `errorCode: 404` or title "Object not found" → not in registry → likely available.
   - `ldhName` present → registered. Extract `events` (registration/expiration dates) and the registrar from the `entities` vcard `fn` field.
6. For .com/.ai and similar where whois works, `whois <domain>` gives registrar, creation, and expiry for registered domains; use it there.
7. Report each domain as taken / available / inconclusive with evidence (DNS IP, RDAP code, registration date).
8. Before purchase, confirm "available" with a registrar lookup (Porkbun/Namecheap/Cloudflare): RDAP 404 is a strong signal but not a guarantee.

## Pitfalls

- whois for new gTLDs (.health, .healthcare, .med, .care) often returns only the TLD's registry record (IANA whois), not the domain record. Empty or "no match" whois output for these TLDs is inconclusive, not evidence of availability — use RDAP.
- Batch the whole candidate list in one shell loop with per-domain timeouts instead of one call per domain.
