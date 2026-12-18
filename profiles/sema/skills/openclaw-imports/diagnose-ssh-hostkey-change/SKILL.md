---
name: "diagnose-ssh-hostkey-change"
description: "SSH \"host key changed/verification failed\" — check for flapping/split-horizon DNS (one name, many machines) before assuming MITM; pin target by IP."
---

# diagnose-ssh-hostkey-change

SSH reports `REMOTE HOST IDENTIFICATION HAS CHANGED`, `host key has changed`, or `host key verification failed`. Before assuming a man-in-the-middle, check whether the hostname is flapping between multiple machines (split-horizon DNS).

## Steps

1. Do not accept the new key yet. Note the new fingerprint SSH printed in the warning.
2. Check whether the name resolves to more than one address:
   - `dig +short <name> A`
   - `ping -c1 -t1 <name>` a few times
   If the name returns different IPs across calls, or a LAN IP vs. a public IP, it is flapping/split-horizon DNS — one name, multiple machines.
3. Keyscan each candidate and compare fingerprints:
   `ssh-keyscan -T 6 <addr> | awk '{print $2}' | ssh-keygen -lf /dev/stdin`
   Run it for the name and for each distinct IP.
4. If different addresses yield different host keys, the "changed" warning is just two machines behind one name — not a compromise.
5. Connect by explicit IP (a stable identifier), not the flapping name:
   `ssh -i <key> -o StrictHostKeyChecking=accept-new <user>@<ip> 'whoami'`
6. Only if a single stable address genuinely changed its key should you treat it as a possible MITM and stop.

## Notes
- Prefer stable identifiers (IP, host) over a name that can resolve to different machines.
- This is a diagnosis, not a fix: it tells you the warning is benign. The real access problem (e.g., the key not being authorized for the user) is separate and must be solved on its own.
