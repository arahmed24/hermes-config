#!/usr/bin/env python3
"""Daily gcal OAuth token keeper.

Purpose: keep the Google Calendar OAuth token healthy so it never
silently rots for days. Two outcomes, both machine-readable:

  OK        -> token is valid; print exactly NO_REPLY (cron stays silent)
  STALE     -> refresh failed (expired/revoked); print a message that
               includes a FRESH one-tap re-auth link for Asif to tap.

Runs under the hermes-agent venv python (has google-api-python-client).
We reuse the existing gcal.py (test + auth-link) rather than re-
implementing OAuth, so this stays in lockstep with the real tool.
"""
import subprocess, sys, os, re

VENV_PY = "/Users/openclaw/.hermes/hermes-agent/venv/bin/python"
GCAL = "/Users/openclaw/.openclaw/workspace/tools/gc/gcal.py"
WORKDIR = "/Users/openclaw/.openclaw/workspace/tools/gc"


def run(args, timeout=45):
    p = subprocess.run(
        [VENV_PY] + args, cwd=WORKDIR,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        timeout=timeout, text=True)
    return p.returncode, (p.stdout or "")


def main():
    # 1) is the current token good? "gcal test" does a tiny list() call.
    rc, out = run(["gcal.py", "test"])
    clean = out.splitlines()
    # NOTE: gcal.py test exits 1 even on success (missing return in
    # its dispatch) -- judge on the "OK —" marker, never on rc.
    ok = any(l.strip().startswith("OK") for l in clean)
    if ok:
        # --no-agent cron: empty stdout = silent.
        return 0

    # 2) token is dead (refresh token expired/revoked) or a hard error.
    #    Hand Asif a one-tap re-auth link. Idempotent: if a pending
    #    auth-link (PKCE file) already exists and is fresh (<12h),
    #    reuse ITS state/verifier instead of minting a new one --
    #    otherwise a second keeper run would orphan a link the user
    #    was about to tap (code would be unexchangeable).
    PKCE = os.path.join(os.path.expanduser("~/.openclaw/secrets"),
                        "gcal-pkce.json")
    link = ""
    pk = None
    if os.path.exists(PKCE):
        import json, time, datetime as _dt
        try:
            pk = json.load(open(PKCE))
            created = _dt.datetime.fromisoformat(pk["created"])
            age_h = (_dt.datetime.now(_dt.timezone.utc) -
                     created).total_seconds() / 3600.0
            if age_h < 12:
                import hashlib, base64, urllib.parse
                ch = base64.urlsafe_b64encode(
                    hashlib.sha256(pk["verifier"].encode()).digest()
                ).rstrip(b"=").decode()
                cid = json.load(open(
                    "/Users/openclaw/.openclaw/workspace/tools/gc/"
                    "client.json"))["installed"]["client_id"]
                link = ("https://accounts.google.com/o/oauth2/v2/auth?"
                        "client_id=" + cid +
                        "&redirect_uri=" + urllib.parse.quote(
                            "http://localhost", safe="") +
                        "&response_type=code"
                        "&scope=" + urllib.parse.quote(
                            "https://www.googleapis.com/auth/calendar") +
                        "&state=" + pk["state"] +
                        "&access_type=offline&prompt=consent"
                        "&code_challenge=" + ch +
                        "&code_challenge_method=S256")
        except Exception:
            pk = None
    if not link:
        # fresh auth-link (gcal.py writes the PKCE file itself)
        rc2, out2 = run(["gcal.py", "auth-link"])
        for line in out2.splitlines():
            line = line.strip()
            if line.startswith("http"):
                link = line
                break
    if not link:
        # Couldn't mint a link either -- escalate raw error, don't lie.
        tail = " | ".join(
            l for l in out2.splitlines() if l.strip())[-400:]
        print("GOOGLE-CAL TOKEN KEEPER: token is invalid and I could not "
              "auto-generate a re-auth link. Last error: " + tail)
        return 0
    msg = ("Google Calendar token expired/revoked again (Testing-mode "
           "7-day rule, or a Google-side revoke). One-tap fix: open this "
           "link, say Continue, and paste back the URL you land on and "
           "I'll finish it: " + link)
    print(msg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
