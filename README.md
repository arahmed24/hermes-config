# Hermes Configuration

This repository contains the configuration, skills, scripts, tools, and plugins for the Hermes agent.

## Contents

- `config.yaml` - Main configuration
- `SOUL.md` - Agent personality
- `skills/` - Custom skills (procedural knowledge)
- `scripts/` - Custom scripts (automation, monitoring)
- `tools/` - Custom tools
- `plugins/` - Plugins

## What's Excluded

The following are excluded via `.gitignore`:
- Secrets (`.env`, `secrets/`)
- Sensitive data (`sessions/`, `logs/`, `cache/`)
- Runtime data (`runtime/`, `state/`)
- Temporary files
- Large files

## Setup

1. Clone the repository:
   ```bash
   git clone git@github.com:arahmed24/hermes-config.git ~/.hermes
   ```

2. Copy secrets from backup:
   ```bash
   # Restore .env and secrets/ from backup
   ```

3. Install dependencies:
   ```bash
   # Install any required dependencies
   ```

## Documentation

- `ARCHITECTURE.md` - System architecture
- `DEPLOYMENT.md` - Deployment guide
- `CONFIGURATION.md` - Configuration guide

## License

Private - All rights reserved
