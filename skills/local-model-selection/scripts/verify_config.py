#!/usr/bin/env python3
"""Verify M2 primary and OpenRouter fallback configuration."""
import yaml, urllib.request, json

# Check config
with open("/Users/openclaw/.hermes/config.yaml") as f:
    cfg = yaml.safe_load(f)

print("=== Hermes Model Configuration ===")
print(f"Primary model: {cfg['model']['provider']}:{cfg['model']['model']}")
print(f"Fallback model: {cfg['fallback_model']}")

# Verify M2 bridge
print("\n=== M2 Bridge Health ===")
try:
    with urllib.request.urlopen("http://10.0.10.193:11435/api/version", timeout=5) as r:
        ver = json.load(r)
        print(f"Ollama version: {ver['version']}")
except Exception as e:
    print(f"M2 bridge unreachable: {e}")

# Verify OpenRouter fallback
print("\n=== OpenRouter Fallback Test ===")
KEY = open("/Users/openclaw/.hermes/secrets/openrouter.txt").read().strip()
body = {
    "model": "qwen/qwen4-35b-a3b",
    "messages": [{"role": "user", "content": "2+2?"}],
    "max_tokens": 500
}
req = urllib.request.Request(
    "https://openrouter.ai/api/v1/chat/completions",
    data=json.dumps(body).encode(),
    headers={"Authorization": f"Bearer {KEY}"}
)
try:
    with urllib.request.urlopen(req, timeout=30) as r:
        resp = json.load(r)
        content = resp['choices'][0]['message'].get('content')
        print(f"Response: {content}")
        print("✓ Fallback working")
except Exception as e:
    print(f"✗ Fallback failed: {e}")