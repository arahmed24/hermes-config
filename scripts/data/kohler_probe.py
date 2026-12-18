#!/usr/bin/env python3
"""One-shot probe of the Kohler DTV+ (same raw-socket method as kohler_monitor)."""
import socket
import json

for host in ("kohlerdtv.tranquillo.casa", "10.0.10.166", "10.0.70.166"):
    try:
        s = socket.create_connection((host, 80), timeout=8)
        s.sendall(b"GET /values.cgi HTTP/1.0\r\nHost: " + host.encode() + b"\r\n\r\n")
        chunks = []
        while True:
            c = s.recv(65536)
            if not c:
                break
            chunks.append(c)
        s.close()
        body = b"".join(chunks).decode("utf-8", "replace").strip()
        sep = body.find("\r\n\r\n")
        if sep != -1:
            body = body[sep:].lstrip("\r\n")
        d = json.loads(body)
        print(host, "-> OK  ip=", d.get("IP"), "time=", d.get("time"),
              "v1=", d.get("valve1_ErrorFatal"), "/", d.get("valve1_ErrorResettable"),
              "v2=", d.get("valve2_ErrorFatal"), "/", d.get("valve2_ErrorResettable"),
              "conns=", d.get("ui1_con_string"), d.get("controller_con_string"), d.get("valve_1_con_string"))
    except Exception as e:
        print(host, "-> FAIL", type(e).__name__, e)
