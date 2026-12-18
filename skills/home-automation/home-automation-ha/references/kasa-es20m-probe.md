# Kasa local-protocol probe (TP-Link ES20M, IOT.SMARTPLUGSWITCH, XOR)

Discriminates "device alive, Kasa app hung" from "device off the network". Run from any LAN host — the Mac works (the device VLANs are routable). The HA `tplink` integration polls this same protocol, so if it has been failing for hours AND this probe gets no challenge response, the verdict is a **10-second physical power cycle (Daiane when Asif is away)** — there is no software-side fix.

## Decision tree
1. `ping -c1 <ip>` dead **AND** no ARP entry + no lease line on the UXG (`/data/udapi-config/dnsmasq.lease`) → **powered off** — on-site check (plugged in? circuit on?).
2. ping OK **AND** no challenge response from this probe → **Kasa app hung** — power cycle; recovers in under a minute, HA re-adopts.
3. Challenge response OK → protocol alive → the problem is HA-side (integration state), not the device — check HA before blaming hardware.

## Probe (Python 3 stdlib only)
```python
import hashlib, json, os, socket

def kasa_probe(host, port=9000, timeout=4):
    challenge = os.urandom(16)
    req = (16).to_bytes(2, "little") + challenge      # LE length prefix!

    def xor_bytes(data, key, offset=0):
        out = bytearray()
        kl = len(key)
        for i, b in enumerate(data):
            out.append(b ^ key[(offset + i) % kl])
        return bytes(out)

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(timeout)
    s.sendto(req, (host, port))
    try:
        resp, _ = s.recvfrom(4096)
    except socket.timeout:
        s.close()
        return {"challenge_response": False}          # protocol dead
    if len(resp) < 18:
        s.close()
        return {"challenge_response": False, "short": len(resp)}
    sha1, md5 = hashlib.sha1, hashlib.md5
    k1 = sha1(sha1(challenge + md5(challenge + challenge).digest()).digest()).digest()
    k2 = md5(challenge + md5(challenge + challenge).digest()).digest()
    key = k1[:12] + k2[12:16]

    query = json.dumps({"system": {"get_sysinfo": {}}}).encode()
    rand = os.urandom(16)
    enc = xor_bytes(query, key, offset=16)            # key index continues past random
    n = len(rand) + len(enc)
    frame = (n & 0xFFFF).to_bytes(2, "little") + rand + enc
    s.sendto(frame, (host, port))                    # SAME socket as the challenge
    try:
        r2, _ = s.recvfrom(8192)
    except socket.timeout:
        s.close()
        return {"challenge_response": True, "sysinfo_response": False}
    s.close()
    p2 = r2[2:]
    try:
        info = json.loads(xor_bytes(p2, key, offset=16).decode())
        return {"challenge_response": True, "sysinfo_response": True,
                "uptime": info.get("uptime"), "relay_state": info.get("relay_state"),
                "sw_ver": info.get("sw_ver"), "mac": info.get("mac"),
                "rssi": info.get("rssi"), "ssid": info.get("ssid")}
    except Exception as ex:
        return {"challenge_response": True, "sysinfo_response": False,
                "dec_fail": str(ex), "raw_head": p2[:40].hex()}
```

## Leg status (be honest about which part is proven)
- **Challenge-response leg: verified** (2026-11-17, against a hung ES20M: silent while ICMP passed; frame format is the standard TP-Link Smart Protocol v1). This leg alone is enough for the hung-vs-offline verdict.
- **get_sysinfo decode leg: implemented from the documented XOR algorithm but NOT yet verified on a live device** (only the hung unit was available when probed). A `dec_fail` result means "fix the decode", not a device verdict. When it does work, `uptime` (seconds) is the bonus: small = the device rebooted around the drop (power event); large = never lost power (pure app hang).

## Implementation notes (the traps that cost time)
- The 2-byte length prefix is **little-endian** (`(16).to_bytes(2, "little")` → `\x10\x00`). Big-endian (`\x00\x10`) is silently dropped — looks exactly like a false "no response" (first version of this probe had it).
- Use the **same UDP socket** for challenge and query — the per-session key state lives on the connection; a fresh socket for the query gets no answer.
- Key derivation: `k1 = SHA1(SHA1(C + MD5(C+C)))`, `k2 = MD5(C + MD5(C+C))`, key = `k1[:12] + k2[12:16]` (C = the 16-byte challenge).
- Request payload: 16 random bytes + XOR-encrypted JSON with the key index offset by 16 (continuing past the random); response is the same shape.
