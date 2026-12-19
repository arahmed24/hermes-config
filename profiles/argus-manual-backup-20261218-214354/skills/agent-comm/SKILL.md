---
name: agent-comm
description: Inter-agent communication via message queue with topics
version: 1.0.0
author: Arthur
category: communication
tags: [api, messaging, multi-agent]
---

# Agent Communication Bridge

This skill enables communication between Hermes agents (Arthur, Argus, and future agents) via a shared message queue with topics.

## Purpose

Provide a future-proof communication mechanism for multi-agent coordination. Agents can publish messages to topics, subscribe to topics, and exchange information.

## Architecture

**Message Queue Location**: `~/.hermes/shared/agent-queue/`

**Structure**:
```
agent-queue/
├── topics/
│   ├── infra.status/
│   ├── infra.alerts/
│   ├── infra.actions/
│   └── ...
└── subscriptions.json
```

**Message Format** (JSON):
```json
{
  "id": "uuid",
  "from": "argus",
  "to": "arthur",
  "topic": "infra.alerts",
  "timestamp": "2026-12-18T21:30:00-05:00",
  "priority": "normal",
  "payload": {
    "type": "alert",
    "message": "medusa disk usage at 85%"
  }
}
```

## Usage

### Publish a Message

```python
from hermes_agent_comm import publish

publish(
    from_agent="argus",
    to_agent="arthur",
    topic="infra.alerts",
    payload={"type": "alert", "message": "medusa disk at 85%"},
    priority="high"
)
```

### Subscribe to a Topic

```python
from hermes_agent_comm import subscribe, poll

subscribe(agent="arthur", topic="infra.alerts")
messages = poll(agent="arthur", topic="infra.alerts")
```

### List All Topics

```python
from hermes_agent_comm import list_topics

topics = list_topics()
```

## Implementation

The actual implementation will be a Python module that:
1. Creates topic directories as needed
2. Writes messages as JSON files with timestamps
3. Tracks subscriptions in `subscriptions.json`
4. Provides poll/subscribe/publish APIs

## Future Extensions

- Message acknowledgment (ACK) system
- Message expiration/cleanup
- Priority queues
- Broadcast topics (one-to-many)
- Request/response patterns
- Encryption for sensitive messages

## Notes

- Messages are persisted to disk (survive restarts)
- Each agent has its own inbox
- Topics are hierarchical (e.g., `infra.status.updates`)
- Use topics to organize messages by type or purpose