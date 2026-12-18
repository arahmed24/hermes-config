#!/usr/bin/env python3
"""Manage Telegram user approval for a Hermes profile.

Usage:
  tg_authz.py check <user_id> [--chat <chat_id>]
      Print resolved identity (getChatMember, when --chat given) and approval status.
  tg_authz.py approve <user_id> --name <display name> [--chat <chat_id>]
      Verify identity (when --chat given), back up, add to telegram-approved.json.
  tg_authz.py remove <user_id>
      Remove from telegram-approved.json (backed up to .bak).

The store is re-read from disk on every inbound message, so no gateway
restart is needed after approve/remove.
"""
import argparse
import json
import os
import re
import shutil
import sys
import time
import urllib.parse
import urllib.request


def profile_root(profile: str) -> str:
    if not profile:
        return os.path.expanduser("~/.hermes")
    return os.path.expanduser(f"~/.hermes/profiles/{profile}")


def get_token(root: str) -> str:
    env = os.path.join(root, ".env")
    if not os.path.exists(env):
        sys.exit(f"no .env at {env}")
    for line in open(env):
        m = re.match(r"\s*TELEGRAM_BOT_TOKEN=(\S+)", line)
        if m:
            return m.group(1)
    sys.exit("TELEGRAM_BOT_TOKEN not found in .env")


def call(tok: str, method: str, **params):
    url = f"https://api.telegram.org/bot{tok}/{method}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=15) as r:
        body = json.load(r)
    if not body.get("ok"):
        sys.exit(f"Bot API {method} failed: {body}")
    return body["result"]


def approved_path(root: str) -> str:
    return os.path.join(root, "platforms", "pairing", "telegram-approved.json")


def load_approved(root: str) -> dict:
    p = approved_path(root)
    if os.path.exists(p):
        with open(p) as f:
            return json.load(f)
    return {}


def save_approved(root: str, data: dict) -> None:
    p = approved_path(root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.exists(p):
        shutil.copy2(p, p + ".bak")
    with open(p, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def identity_line(tok: str, chat: str, uid: str):
    if not chat:
        return "  identity: (no --chat; getChatMember skipped)"
    r = call(tok, "getChatMember", chat_id=chat, user_id=uid)
    u = r.get("user", {})
    name = " ".join(x for x in (u.get("first_name"), u.get("last_name")) if x)
    return f"  identity: {name} @{u.get('username') or '?'} (status: {r.get('status')})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["check", "approve", "remove"])
    ap.add_argument("user_id")
    ap.add_argument("--name")
    ap.add_argument("--chat")
    ap.add_argument("--profile")
    a = ap.parse_args()
    root = profile_root(a.profile)
    tok = get_token(root)
    data = load_approved(root)
    uid = a.user_id

    print(identity_line(tok, a.chat, uid))

    if a.action == "check":
        entry = data.get(uid, {})
        print(f"  approved: {'yes' if uid in data else 'no'}"
              + (f" ({entry.get('user_name')})" if entry else ""))
        return
    if a.action == "approve":
        if not a.name:
            sys.exit("--name required for approve")
        data[uid] = {"user_name": a.name, "approved_at": time.time()}
        save_approved(root, data)
        print(f"approved {uid} as '{a.name}' (live — no restart needed)")
        with open(approved_path(root)) as f:
            print("--- final state:")
            print(f.read())
        return
    if uid in data:
        del data[uid]
        save_approved(root, data)
        print(f"removed {uid}")
    else:
        print(f"{uid} not in approved list")


if __name__ == "__main__":
    main()
