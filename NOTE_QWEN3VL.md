# Qwen3-VL-4B Compatibility Note

## Current Status

The NVIDIA vLLM container (25.10-py3) with vLLM 0.10.2 uses transformers 4.56.1, which **does not support Qwen3-VL** architecture yet. Qwen3-VL is a very new model that requires transformers >= 4.57+ or the latest from source.

## Solutions

### Option 1: Use Qwen2.5 Models (Currently Working)
The vLLM container works with Qwen2.5 models:
- `Qwen/Qwen2.5-Math-1.5B-Instruct` ✅
- `Qwen/Qwen2.5-7B-Instruct` ✅
- `Qwen/Qwen2.5-VL-7B-Instruct` ✅ (if you need vision)

### Option 2: Wait for vLLM Update
Wait for NVIDIA to release a newer vLLM container that includes transformers with Qwen3-VL support.

### Option 3: Upgrade Transformers (May Break vLLM)
You can upgrade transformers, but it may cause compatibility issues with vLLM 0.10.2:

```dockerfile
RUN pip3 uninstall -y transformers && \
    pip3 install --no-cache-dir transformers>=4.57.0 || \
    pip3 install --no-cache-dir git+https://github.com/huggingface/transformers.git
```

**Warning**: This may cause `ModuleNotFoundError: ProcessorMixin` errors.

### Option 4: Use Different PDF Conversion Approach
For now, you could:
1. Use Qwen2.5-VL-7B-Instruct which has vision capabilities
2. Or use a different service/API that supports Qwen3-VL

## Testing

Currently testing with `Qwen/Qwen2.5-Math-1.5B-Instruct` to verify vLLM server works end-to-end. Once confirmed, we can document the Qwen3-VL limitation.

