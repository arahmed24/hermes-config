#!/usr/bin/env python3
"""Test if an OpenRouter model is a reasoning model by checking token usage."""
import sys, json, urllib.request

KEY = open("/Users/openclaw/.hermes/secrets/openrouter.txt").read().strip()
MODEL = sys.argv[1] if len(sys.argv) > 1 else "qwen/qwen4-35b-a3b"
MAX_TOKENS = int(sys.argv[2]) if len(sys.argv) > 2 else 100

body = {
    "model": MODEL,
    "messages": [{"role": "user", "content": "2+2?"}],
    "max_tokens": MAX_TOKENS
}

req = urllib.request.Request(
    "https://openrouter.ai/api/v1/chat/completions",
    data=json.dumps(body).encode(),
    headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"}
)

try:
    with urllib.request.urlopen(req, timeout=30) as r:
        resp = json.load(r)
        msg = resp['choices'][0]['message']
        usage = resp.get('usage', {})
        
        print(f"Model: {MODEL}")
        print(f"Max tokens: {MAX_TOKENS}")
        print(f"Content: {msg.get('content', 'null')}")
        print(f"Finish reason: {resp['choices'][0].get('finish_reason')}")
        
        if 'reasoning_tokens' in str(usage):
            print(f"⚠️  Reasoning model detected")
            print(f"Usage: {usage}")
        else:
            print(f"✓ Standard model (no reasoning tokens)")
            
except Exception as e:
    print(f"Error: {e}")