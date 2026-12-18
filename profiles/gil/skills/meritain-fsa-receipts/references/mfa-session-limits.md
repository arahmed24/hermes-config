# MFA session limits & the "about:blank" nuke

## What kills the verify page
`nonnav.js` installs an inactivity watchdog: after 540s (9 min) without a user event (click, keydown, mousemove, scroll, ...), it shows `#sessionTimeoutModal` and 30s later does `window.location.href = '/account/logout'` (ends up at about:blank). Separately, ANY ajax 401 on the portal redirects straight to `/account/logout` (`healthConnectCommon.ajax` fail handler).

- A page-internal `setInterval` dispatching synthetic mousemove/scroll/focusin every ~20s keeps the CLIENT watchdog quiet (the listener is a plain DOM event listener — no isTrusted check). **But the pending session still dies around ~10 min anyway:** the server expires the pre-OTP session, the page's periodic session refresh gets 401, and the ajax-401 redirect fires. Keepalive cannot extend a pending MFA session; only completing the OTP does. Authenticated sessions live much longer (~45 min idle observed) — the nuke risk is concentrated on the MFA window.
- Don't inject a GLOBAL timer killer (overriding `window.setTimeout` broadly) into the verify/portal pages: it disables the session-refresh timers the server expects, which shortens the session. Only ever block the specific bridge auto-submit string (`document.forms[0].submit`), and only on the Working page.

## Timing numbers (observed)
- Aetna OTP **email** arrival after GenerateOTP: 52s to 13 min, typically 1–5 min. Unreliable inside a 10-min window; it can land a minute after a 6-min poll window closed.
- **SMS** OTP: typically seconds. The fast path when email is late or the session is aging.
- A code is valid ~10 min, single-use; every GenerateOTP/regeneration invalidates prior codes.
- Per pending session: max **2 new codes** and **3 code-entry attempts** before a temporary lock. A fresh login (fresh pending session) resets the counters.

## Polling the code email (run in the TERMINAL — himalaya is not on browser_exec's PATH)
himalaya occasionally takes >20s on a single call; keep a 25s timeout and tolerate an empty poll rather than aborting the loop.

```sh
LAST_ID=<highest Aetna msg id seen before GenerateOTP>   # e.g. from the previous envelope list
for i in $(seq 1 20); do
  OUT=$(timeout 25 himalaya --account daiane envelope list --page-size 5 2>/dev/null)
  ID=$(echo "$OUT" | grep -iE 'aetna' | grep -i 'verif' | head -1 | grep -oE '│[[:space:]]*[0-9]+[[:space:]]*│' | tr -d '│ ')
  if [ -n "$ID" ] && [ "$ID" -gt $LAST_ID ]; then
    timeout 25 himalaya --account daiane message read $ID 2>/dev/null | grep -oE '[0-9]{6}' | head -1
    break
  fi
  sleep 15
done
```

The subject is "Here's the website verification code you requested. intended for amenodaiane@gmail.com.", from sender "Aetna"; the 6-digit code sits in the body.
