#!/usr/bin/env python3
"""
Argus Discovery Script
Verifies live infrastructure reachability, documents access gaps, publishes status to agent queue.
"""
import json
import socket
import subprocess
import sys
import urllib.request
import ssl
from datetime import datetime
from pathlib import Path

# Add agent queue to path
sys.path.insert(0, str(Path.home() / ".hermes" / "shared" / "agent-queue"))
from agent_comm import publish

# Load UniFi API key from secrets store
SECRETS = Path.home() / ".hermes" / "secrets"


def load_unifi():
    """Return (api_key, site_id) from ~/.hermes/secrets/unifi.txt, or (None, None)."""
    try:
        cfg = {}
        for line in (SECRETS / "unifi.txt").read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            cfg[k.strip()] = v.strip()
        return cfg.get("api_key"), cfg.get("site_id")
    except Exception:
        return None, None


def check_unifi_devices(timeout: float = 8.0):
    """Query the UniFi Cloud Key integration API for live device state.

    Returns a list of {name, model, state, ip, firmware} or None on failure.
    """
    api_key, site_id = load_unifi()
    if not api_key or not site_id:
        return None
    url = f"https://192.168.1.21/proxy/network/integration/v1/sites/{site_id}/devices"
    req = urllib.request.Request(url, headers={
        "X-API-KEY": api_key,
        "Accept": "application/json",
    })
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE  # Cloud Key uses self-signed cert
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            data = json.load(resp).get("data", [])
        return [
            {
                "name": d.get("name"),
                "model": d.get("model"),
                "state": d.get("state"),
                "ip": d.get("ipAddress"),
                "firmware": d.get("firmwareVersion"),
            }
            for d in data
        ]
    except Exception:
        return None

# Infrastructure inventory (verified 2026-12-18)
INFRASTRUCTURE = {
    "network": {
        "unifi_uxg": {"ip": "192.168.1.1", "port": 443, "desc": "UniFi UXG Fiber router"},
        "cloud_key": {"ip": "192.168.1.21", "port": 443, "desc": "UniFi Cloud Key"},
    },
    "proxmox": {
        "hestia": {"ip": "192.168.1.211", "port": 8006, "desc": "Lenovo ThinkCentre M920q (HA VM 101)"},
        "ares": {"ip": "192.168.1.160", "port": 8006, "desc": "TRX40 3960X (vLLM metis)"},
        "athena": {"ip": "10.0.50.100", "port": 8006, "desc": "thunder + medusa Caddy host"},
        "ws2202": {"ip": "192.168.1.100", "port": 22, "desc": "PVE 9.2.26, no VMs"},
    },
    "servers": {
        "medusa": {"ip": "10.0.50.120", "port": 22, "desc": "Debian 13, Caddy host"},
        "metis": {"ip": "192.168.1.165", "port": 22, "desc": "vLLM qwen38 (vLLM intentionally stopped for NeMo parakeet training by Fasih)"}
    },
    "home_automation": {
        "home_assistant": {"ip": "192.168.1.221", "port": 8123, "desc": "HA 2026.10"},
    },
    "local_ai": {
        "m5_mac_studio": {"ip": "10.0.10.103", "port": 11435, "desc": "Ollama qwen4-35b-a3b"},
        "m2_mac_studio": {"ip": "10.0.10.193", "port": 22, "desc": "Hermes host"},
    },
}

# Access gaps (as of 2026-12-19, updated)
ACCESS_GAPS = []
# RESOLVED 2026-12-18:
#   - HA secret: user generated a fresh long-lived token, stored in ~/.hermes/secrets/homeassistant.txt
#     Verified: /api/ returns "API running.", /api/states returns 1770 entities.
#   - Proxmox SSH: all 4 nodes (athena, hestia, ares, ws2202) accessible via
#     ~/.ssh/id_ed25519_hermes_automation. No API tokens needed.
#   - UniFi Cloud Key API: key in ~/.hermes/secrets/unifi.txt, verified working
#   - Cloud Key SSH: root@192.168.1.21 via ~/.ssh/id_ed25519_hermes_automation
#   - UXG SSH: arahmed@192.168.1.1 (root) via ~/.ssh/id_ed25519_hermes_automation
#   - athena SSH: root@10.0.50.100 via ~/.ssh/id_ed25519_hermes_automation (key added 2026-12-18)
#   - hestia SSH: root@192.168.1.211 via ~/.ssh/id_ed25519_hermes_automation (key added 2026-12-18)
#     Node = Lenovo ThinkCentre M920q (NOT SE350). VM 101 = HA @ 192.168.1.221.
#     VMs 100/102 "UnifiServer" DELETED 2026-12-18 (user-approved; leftovers, UniFi runs on Cloud Key).
#     Storage 'homedata-backup' (dead CIFS 192.168.1.240) REMOVED from PVE 2026-12-18 (option b).
#     Orphan file vm-102-disk-0.qcow2 may still sit on 192.168.1.240 — manual cleanup if that NAS returns.
#   - ares SSH: root@192.168.1.160 via ~/.ssh/id_ed25519_hermes_automation (key added 2026-12-18)
#     Hosts VM 100 "metis" (192.168.1.165, 20cpu/46GiB, agent:1).
#     metis reachable via guest agent: ssh root@192.168.1.160 'qm guest exec 100 -- ...'
#     Direct SSH to metis denied. vLLM :8001 NOT running (NeMo parakeet training active instead).
#   - ws2202 SSH: root@192.168.1.100 via ~/.ssh/id_ed25519_hermes_automation (key added 2026-12-18)
#     NOTE: ws2202 is at .100, NOT .102 (.102 is a different Ubuntu machine).
#     No VMs running. PVE 9.2.26.
# RESOLVED 2026-12-19:
#   - medusa SSH: Direct SSH works from M2 via ~/.ssh/id_ed25519_medusa (user: arahmed)
#     Docker access: via `sg docker -c "docker ..."` (arahmed added to docker group)
#     Fallback: Proxmox guest agent through athena (VM 101, agent:1)
#     -> ssh root@10.0.50.100 'qm guest exec 101 -- /bin/sh -c "<cmd>"'
#   - thunder/TrueNAS: reachable via Proxmox guest agent through athena (VM 100, agent:1)
#     TrueNAS SCALE 25.10.6 at 10.0.50.110, access via midclt
#     -> ssh root@10.0.50.100 'qm guest exec 100 -- midclt call <method>'
# NOTES 2026-12-19:
#   - metis: vLLM :8001 intentionally stopped for NeMo parakeet fine-tuning training (Fasih using infrastructure)
#   - Garage U7 Lite: OFFLINE as of discovery run 2026-12-19 01:57 EST
#   - UXG router: Port 443 unreachable (router functional - UniFi devices reporting normally)


def check_reachability(ip: str, port: int, timeout: float = 3.0) -> bool:
    """Check if host:port is reachable via TCP."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((ip, port))
        sock.close()
        return result == 0
    except Exception:
        return False


def check_ssh(ip: str, user: str = "root", timeout: float = 5.0) -> bool:
    """Check if SSH is accessible (publickey auth only, using automation key)."""
    try:
        result = subprocess.run(
            ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=3", "-o", "StrictHostKeyChecking=no",
             "-i", str(Path.home() / ".ssh" / "id_ed25519_hermes_automation"),
             f"{user}@{ip}", "true"],
            capture_output=True,
            timeout=timeout,
        )
        return result.returncode == 0
    except Exception:
        return False


def check_medusa_ssh(timeout: float = 5.0) -> bool:
    """Check direct SSH to medusa (10.0.50.120) using medusa-specific key.
    
    Direct SSH works from M2 Mac Studio with user `arahmed` and key ~/.ssh/id_ed25519_medusa.
    """
    try:
        result = subprocess.run(
            ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=3", "-o", "StrictHostKeyChecking=no",
             "-i", str(Path.home() / ".ssh" / "id_ed25519_medusa"),
             "arahmed@10.0.50.120", "true"],
            capture_output=True,
            timeout=timeout,
        )
        return result.returncode == 0
    except Exception:
        return False


def check_medusa_via_agent(timeout: float = 15.0) -> bool:
    """Check medusa reachability via Proxmox guest agent through athena (fallback method).

    Medusa is VM 101 on athena (10.0.50.100) with the guest agent enabled.
    This is a fallback if direct SSH fails.
    """
    try:
        result = subprocess.run(
            ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
             "-o", "StrictHostKeyChecking=no", "-i",
             str(Path.home() / ".ssh" / "id_ed25519_hermes_automation"),
             "root@10.0.50.100",
             "qm guest exec 101 -- /bin/hostname"],
            capture_output=True,
            timeout=timeout,
            text=True,
        )
        return result.returncode == 0 and "medusa" in result.stdout
    except Exception:
        return False


def check_truenas_via_agent(timeout: float = 20.0):
    """Check thunder/TrueNAS reachability via Proxmox guest agent through athena.

    thunder is VM 100 on athena (10.0.50.100), TrueNAS SCALE 25.10.6 at
    10.0.50.110, guest agent enabled. Access via midclt (local TrueNAS CLI).
    Returns dict with pool info, or None on failure.
    """
    try:
        result = subprocess.run(
            ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
             "-o", "StrictHostKeyChecking=no", "-i",
             str(Path.home() / ".ssh" / "id_ed25519_hermes_automation"),
             "root@10.0.50.100",
             "qm guest exec 100 -- /bin/sh -c 'midclt call pool.dataset.get_instances 2>/dev/null | head -c 200; echo; zpool list -H -o name,size,alloc,cap,health 2>/dev/null'"],
            capture_output=True,
            timeout=timeout,
            text=True,
        )
        if result.returncode != 0:
            return None
        # Parse the JSON out-data field
        import json as _json
        try:
            envelope = _json.loads(result.stdout)
            out = envelope.get("out-data", "")
        except Exception:
            out = result.stdout
        return {"raw": out.strip()}
    except Exception:
        return None


def discover():
    """Run discovery and publish results to agent queue."""
    results = {
        "timestamp": datetime.now().isoformat(),
        "reachable": [],
        "unreachable": [],
        "access_gaps": ACCESS_GAPS,
    }

    # Check all infrastructure
    for category, hosts in INFRASTRUCTURE.items():
        for name, config in hosts.items():
            ip = config["ip"]
            port = config["port"]
            desc = config["desc"]
            
            if check_reachability(ip, port):
                results["reachable"].append({
                    "category": category,
                    "name": name,
                    "ip": ip,
                    "port": port,
                    "desc": desc,
                })
            else:
                results["unreachable"].append({
                    "category": category,
                    "name": name,
                    "ip": ip,
                    "port": port,
                    "desc": desc,
                })

    # Check medusa SSH (direct access via medusa-specific key, with agent fallback)
    medusa_ssh_ok = check_medusa_ssh()
    medusa_agent_ok = check_medusa_via_agent()
    if medusa_ssh_ok:
        results["medusa_ssh"] = "accessible_direct"
    elif medusa_agent_ok:
        results["medusa_ssh"] = "accessible_via_agent"
    else:
        results["medusa_ssh"] = "inaccessible"

    # Check hestia SSH (PVE node hosting HA VM 101)
    hestia_ok = check_ssh("192.168.1.211")
    results["hestia_ssh"] = "accessible" if hestia_ok else "inaccessible"

    # Check ares SSH (PVE node hosting metis VM 100)
    ares_ok = check_ssh("192.168.1.160")
    results["ares_ssh"] = "accessible" if ares_ok else "inaccessible"

    # Check ws2202 SSH (PVE node, no VMs)
    ws2202_ok = check_ssh("192.168.1.100")
    results["ws2202_ssh"] = "accessible" if ws2202_ok else "inaccessible"

    # Check thunder/TrueNAS via Proxmox guest agent through athena (midclt)
    truenas = check_truenas_via_agent()
    results["truenas"] = "accessible_via_agent" if truenas else "inaccessible"
    if truenas:
        results["truenas_pools"] = truenas.get("raw", "")

    # Query UniFi Cloud Key for live device state (API key from secrets store)
    devices = check_unifi_devices()
    if devices is not None:
        results["unifi_devices"] = devices
        results["unifi_offline"] = [d["name"] for d in devices if d["state"] != "ONLINE"]
    else:
        results["unifi_devices"] = None
        results["unifi_offline"] = None

    # Publish to agent queue
    publish(
        from_agent="argus",
        to_agent="arthur",
        topic="infra.status",
        payload=results,
        priority="normal",
    )

    # Also print summary
    print(f"Discovery complete: {len(results['reachable'])} reachable, {len(results['unreachable'])} unreachable")
    print(f"Access gaps: {len(results['access_gaps'])}")

    if results.get("unifi_devices") is not None:
        devices = results["unifi_devices"]
        offline = results["unifi_offline"] or []
        print(f"UniFi devices: {len(devices)} total, {len(offline)} offline")
        if offline:
            print("  OFFLINE: " + ", ".join(offline))

    if results["unreachable"]:
        print("\nUnreachable hosts:")
        for host in results["unreachable"]:
            print(f"  - {host['name']} ({host['ip']}:{host['port']})")

    return results


if __name__ == "__main__":
    discover()