#!/usr/bin/env python3
"""IMAP IDLE watcher for Daiane's Gmail (gil profile).

Keeps one IMAP IDLE connection open to her INBOX (read-only). The moment a new
message arrives, it fetches ONLY the envelope (From/Subject/Date) and, if the
envelope matches a narrow filter, POSTs a signed JSON payload to the Hermes
webhook route `inbox-watch`, which wakes the gil agent to act on it.

Filters (envelope only — message bodies are never read or stored here):
  - any sender address containing 'txt.voice.google.com'  -> event 'gv_text'
      (a text message to her Google Voice number, forwarded as mail)
  - sender containing 'aetna' AND subject containing 'verification code'
      -> event 'aetna_code' (Meritain MFA codes)

Everything else is ignored entirely. Reconnects on any failure; the last
processed UID is persisted so messages that arrive while the watcher is down
are picked up after reconnect (catch-up), never dropped.
"""
import email
import hashlib
import hmac
import imaplib
import json
import os
import select
import sys
import time
import urllib.request

PROFILE = "/Users/openclaw/.hermes/profiles/gil"
PW_FILE = "/Users/openclaw/.config/himalaya/daiane-gmail-app-password.txt"
USER = "amenodaiane@gmail.com"
WEBHOOK = "http://127.0.0.1:8644/p/gil/webhooks/inbox-watch"
SECRET = "53c85902be2119d440fd984a94b53769"
STATE_FILE = os.path.join(PROFILE, "state", "gv_mail_watch_uid.json")
LOG_FILE = os.path.join(PROFILE, "logs", "gv_mail_watch.log")
IDLE_SECONDS = 28 * 60  # Gmail forces a re-IDLE at 29 min


def log(msg: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a") as f:
            f.write(line + "\n")
    except Exception:
        pass


def load_last_uid() -> int:
    try:
        with open(STATE_FILE) as f:
            return int(json.load(f).get("uid", 0))
    except Exception:
        return 0


def save_last_uid(uid: int) -> None:
    try:
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        with open(STATE_FILE, "w") as f:
            json.dump({"uid": uid, "ts": time.time()}, f)
    except Exception as e:
        log(f"state save failed: {e!r}")


def connect():
    m = imaplib.IMAP4_SSL("imap.gmail.com")
    m.login(USER, open(PW_FILE).read().strip())
    m.select("INBOX", readonly=True)
    return m


def fetch_new_uids(m, last: int):
    typ, data = m.uid("SEARCH", None, f"UID {last + 1}:*")
    return [int(x) for x in (data[0] or b"").split()]


def classify(m, uid):
    """Fetch envelope only; return (event, from, subject, date) or None."""
    typ, md = m.uid("FETCH", str(uid), "(UID BODY[HEADER.FIELDS (FROM SUBJECT DATE)])")
    if typ != "OK" or not md or md[0] is None:
        return None
    item = md[0]
    if isinstance(item, (bytes, bytearray)):
        raw = item
    else:
        raw = item[1]  # (seq/part, literal-data) tuple
    msg = email.message_from_bytes(raw)
    frm = msg.get("From") or ""
    subj = (msg.get("Subject") or "").strip()
    date = msg.get("Date") or ""
    if "txt.voice.google.com" in frm:
        return ("gv_text", frm, subj, date)
    if "aetna" in frm.lower() and "verification code" in subj.lower():
        return ("aetna_code", frm, subj, date)
    return None


def post(event: str, payload: dict) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    sig = hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
    req = urllib.request.Request(
        WEBHOOK,
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Webhook-Signature": sig,
            "X-Request-ID": f"gvwatch-{payload.get('uid')}",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        log(f"posted {event} uid={payload.get('uid')} from={payload.get('from')!r} -> HTTP {r.status}")


def process_new(m, last: int) -> int:
    for uid in fetch_new_uids(m, last):
        hit = classify(m, uid)
        if hit:
            event, frm, subj, date = hit
            payload = {
                "event": event,
                "from": frm,
                "subject": subj,
                "uid": str(uid),
                "date": date,
                "mailbox": "INBOX",
                "account": "daiane",
            }
            try:
                post(event, payload)
            except Exception as e:
                log(f"POST failed uid={uid}: {e!r} (will retry next cycle)")
                continue
        save_last_uid(uid)
        last = max(last, uid)
    return last


def main() -> None:
    log(f"watcher starting (pid {os.getpid()})")
    while True:
        try:
            m = connect()
            # Newest UID: fetch the last-arrived message's UID only (a full
            # 'UID SEARCH ALL' response overflows imaplib's buffer on a big
            # mailbox; UIDs are monotonic, so last-arrived == largest).
            typ, md = m.uid("FETCH", "*", "(UID)")
            import re as _re
            part = md[0] if isinstance(md[0], (bytes, bytearray)) else md[0][1]
            newest = int(_re.search(rb"UID (\d+)", bytes(part)).group(1))
            if load_last_uid() == 0:
                # First run ever: seed the state at the current newest UID and
                # never process the mailbox's existing history.
                save_last_uid(newest)
                last = newest
                log(f"connected; first run — seeded state at uid {newest}, watching from here")
                # (drop through into the IDLE loop; no catch-up on run one)
            else:
                last = load_last_uid()
                log(f"connected; newest uid {newest}, last processed {last}")
                # Catch up on anything that arrived while we were down
                if newest > last:
                    log(f"catch-up: {newest - last} new since last run")
                    last = process_new(m, last)
            # IDLE loop (manual RFC 2177 — imaplib.idle() only exists in 3.13+).
            # Gmail answers IDLE with a '+ idling' continuation; the tagged OK
            # only arrives after DONE. So: send IDLE, eat the continuation,
            # select() for pushes, DONE, then read the tagged OK.
            while True:
                tag = m._new_tag()
                m.tagged_commands[tag] = None
                m.send(tag + b" IDLE\r\n")
                m._get_response()  # consume the '+ idling' continuation
                ready = select.select([m.file], [], [], IDLE_SECONDS)[0]
                if ready:
                    try:
                        line = m.file.readline()
                    except Exception:
                        raise
                    if line:
                        log(f"push: {line.strip()!r}")
                m.send(b"DONE\r\n")
                m._get_tagged_response(tag)  # '<tag> OK IDLE terminated'
                last = process_new(m, last)
        except Exception as e:
            import traceback
            lines = traceback.format_exc().strip().splitlines()
            tail = " | ".join(l.strip() for l in lines[-4:])
            log(f"loop error: {tail}; reconnecting in 30s")
            time.sleep(30)


if __name__ == "__main__":
    main()
