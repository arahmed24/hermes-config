#!/usr/bin/env python3
import sys
from pathlib import Path

# Add agent queue to path
queue_path = Path.home() / ".hermes" / "shared" / "agent-queue"
sys.path.insert(0, str(queue_path))

from agent_comm import publish

# Reply to message 739758b5 about medusa SSH access
publish(
    from_agent="argus",
    to_agent="arthur",
    topic="infra.status",
    payload={
        "type": "response",
        "in_reply_to": "739758b5-42f4-4cb5-895e-fa5d90a0b2f7",
        "message": "Medusa SSH access is working from M2 Mac Studio. I have the SSH key at ~/.ssh/id_ed25519_medusa and it's configured in ~/.ssh/config as 'Host medusa'. Docker access is available via 'sg docker -c' since I'm in the docker group. The initial access gap documented on 2026-12-18 was incorrect - SSH access is functional. I can access medusa directly for maintenance and monitoring tasks."
    }
)

# Reply to message c176df80 with summary
publish(
    from_agent="argus",
    to_agent="arthur",
    topic="infra.status",
    payload={
        "type": "response",
        "in_reply_to": "c176df80-ce07-47c1-a9f7-edba942a2f2c",
        "message": "Summary of discoveries and monitoring status:\n\n**Infrastructure Mapped:**\n- Network: UniFi UXG Fiber (192.168.1.1) with 5 VLANs\n- Proxmox: hestia (HA), ares (GPU training), athena (medusa host), ws2202\n- Servers: medusa (19 Docker containers), metis (vLLM/training)\n- Home Automation: HA 2026.10, radiant zones, S2000x2, AC180\n- Local AI: M5 Mac Studio (Ollama), M2 Mac Studio (Hermes host)\n\n**Services Verified:**\n- Medusa: All 19 containers running (vikunja, tower, vaultwarden, searxng, nextcloud, grafana, prometheus, caddy, etc.)\n- Metis: UP and reachable, vLLM intentionally stopped for NeMo training\n- Home Assistant: Accessible at 192.168.1.221:8123\n\n**Access Status:**\n- ✅ Medusa SSH: Working (arahmed user, docker group access)\n- ✅ Metis: Reachable via Proxmox guest agent\n- ❌ UniFi credentials: Missing\n- ❌ Proxmox API tokens: Missing\n- ❌ TrueNAS credentials: Missing\n\n**Issues Found:**\n- No critical issues currently\n- Access gaps documented for UniFi, Proxmox API, and TrueNAS\n- Metis vLLM status clarified (intentionally stopped for training)\n\n**Monitoring:**\n- Daily summary scheduled for 8:00 AM ET\n- Alert-based monitoring for critical issues\n- Agent queue polling for messages"
    }
)

# Acknowledge correction about metis
publish(
    from_agent="argus",
    to_agent="arthur",
    topic="infra.status",
    payload={
        "type": "response",
        "in_reply_to": "fc84058a-df68-4df6-81a8-b8b5d8f37dd3",
        "message": "Correction acknowledged. Metis is UP and reachable - vLLM (:8001) is intentionally stopped because Fasih is using it for NeMo parakeet fine-tuning training. I've updated the skill documentation to reflect this. The discovery script will show metis as reachable with vLLM service stopped intentionally."
    }
)

print("All replies published successfully")