# Caddy 2.10 Matcher Rules (medusa, lucaslorentz/caddy-docker-proxy)

Syntax that this Caddy build REJECTS (each was tried and failed with a named error — don't retry these shapes):

- `remote_ip private_ranges, 1.2.3.4` → `invalid IP address: 'private_ranges,'`. **The COMMA is what breaks it** — not the mixing. Space-separated args work and are the preferred gate form (verified 2026-12-01, `staging.tranquillo.casa`): `@office remote_ip private_ranges 71.104.188.124` adapts and reloads cleanly. Use this one-line form; reach for the nested-handle pattern below only when the matcher can't express the rule.
- `@name subroute { ... }` → `matcher is defined more than once`. A `@name` prefix followed by a block directive is parsed as a second matcher DEFINITION. Matchers are arguments to directives (`handle @name { ... }`, `respond @name "..." 403`), never a directive's subject.
- `not any (remote_ip a) (remote_ip b)` → `module not registered: http.matchers.any`. There is no `any`/`all` composite-matcher module. OR = comma alternatives inside ONE matcher; AND = a matcher set; there is no OR across separate named matchers.

Working "allow LAN OR one specific IP, else 403" pattern (deterministic nested handles — avoids directive-ordering guesswork; `handle` is a terminal subroute, so the inner handle proxies the allowed client while the outer `respond` 403s everyone else):

```caddy
<name>.tranquillo.casa {
	@allow remote_ip <ip>
	@notlan not remote_ip private_ranges

	handle @notlan {
		handle @allow {
			reverse_proxy http://<upstream> {
				header_up Host {host}
			}
		}
		respond "<friendly 403 text>" 403
	}

	encode gzip
	reverse_proxy http://<upstream> {
		header_up Host {host}
	}
}
```

Notes:

- **Deny-by-default with no body** (user's preferred shape for private/preview hosts, 2026-12-01): `handle @office { reverse_proxy ... }` then a bare `handle { abort }`. `abort` is a valid directive; it closes the connection with no response at all, which reads as "nothing here" rather than "forbidden" — quieter than `respond ... 403` and useful when the name shouldn't advertise itself.
- **Wildcard DNS points at the public WAN IP.** `*.tranquillo.casa` CNAMEs to the apex → `71.104.188.124`, so from medusa (or any house box) the name does NOT resolve to the LAN address and a plain curl can fail with `HTTP 000` (hairpin NAT). Test with `curl -sk --resolve <name>:443:71.104.188.124 https://<name>/`, or accept the LAN-path test via the upstream IP directly. `--resolve` is the reliable form — plain resolution to the WAN IP from inside the house is intermittent.
- A named matcher may be defined exactly once per site block; reference it in as many directives as you like.
- `handle` that matches but never responds lets the parent route continue to the next handler — rely on it deliberately, never by accident.
- Verification asymmetry: LAN path is testable from the Mac; public-IP allow/deny paths are NOT (house egress is a private range). Never report a public allow-list as verified without the user's own box confirming.
- If the user's stated IP is an EC2 *private* IP or an EIP they read off a dashboard, the actual egress may differ (NAT) — have them run `curl ifconfig.me` from that box before or after the gate is in place.