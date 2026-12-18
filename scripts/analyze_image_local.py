#!/usr/bin/env python3
"""
Local vision analysis using Ollama with longer timeout
"""
import sys
import base64
import requests
import json

def analyze_image_local(image_path: str, question: str, model: str = "qwen3-vl:8b", host: str = "http://localhost:11434", timeout: int = 300):
    """Analyze image using local Ollama instance"""
    
    # Read and encode image
    with open(image_path, "rb") as f:
        image_data = base64.b64encode(f.read()).decode('utf-8')
    
    # Prepare request
    url = f"{host}/api/generate"
    payload = {
        "model": model,
        "prompt": question,
        "images": [image_data],
        "stream": False
    }
    
    try:
        response = requests.post(url, json=payload, timeout=timeout)
        response.raise_for_status()
        result = response.json()
        return result.get("response", "No response")
    except requests.exceptions.Timeout:
        return f"Error: Request timed out after {timeout}s. Model may be too large for available RAM."
    except Exception as e:
        return f"Error: {e}"

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: analyze_image_local.py <image_path> <question> [model] [host] [timeout]")
        sys.exit(1)
    
    image_path = sys.argv[1]
    question = sys.argv[2]
    model = sys.argv[3] if len(sys.argv) > 3 else "qwen3-vl:8b"
    host = sys.argv[4] if len(sys.argv) > 4 else "http://localhost:11434"
    timeout = int(sys.argv[5]) if len(sys.argv) > 5 else 300
    
    result = analyze_image_local(image_path, question, model, host, timeout)
    print(result)