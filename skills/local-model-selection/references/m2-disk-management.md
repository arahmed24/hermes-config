# M2 Disk Management for Model Downloads

## Current State (2026-12-04)
- Total disk: 228 GB
- Used: 93% (212 GB)
- Free: ~15 GB
- **Cannot fit 36-47 GB GGUF files**

## Model Sizes
|| Model | Size | Fits? ||
||-------|------|-------|
|| laguna-xs-2.1 | 20.3 GB | Yes (with ~5 GB free) ||
|| Qwen4-35B-A3B GGUF | ~36-47 GB | **No** ||

## Options for Qwen4 Local
1. **Free up disk space** - Clean old models in `~/.ollama/models`
2. **Use OpenRouter** - Cloud endpoint, works well
3. **Wait for better releases** - Smaller quantizations expected

## Disk Check Command
```bash
df -h /
```

## Cleanup Old Models
```bash
# List models
ollama list

# Remove unused
ollama rm <model-name>
```