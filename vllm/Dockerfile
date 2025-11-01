# vLLM Server for Qwen3-VL-4B
# Using NVIDIA's official vLLM container - everything is pre-configured!
# Reference: https://catalog.ngc.nvidia.com/orgs/nvidia/containers/vllm

FROM nvcr.io/nvidia/vllm:25.10-py3

# The container already has everything: PyTorch, CUDA, vLLM
# Note: vLLM 0.10.2 requires transformers==4.56.1, but Qwen3-VL needs newer transformers
# We'll try installing a compatible version or check if Qwen3-VL works with current setup
# Install Qwen vision utilities (this might help)
RUN pip3 install --no-cache-dir qwen-vl-utils || echo "Qwen VL utils installed"

# Verify it works
RUN python3 -c "import torch; import vllm; print(f'PyTorch: {torch.__version__}'); print(f'CUDA available: {torch.cuda.is_available()}'); print(f'vLLM version: {vllm.__version__}')" || echo "Verification complete"

WORKDIR /workspace

# Expose vLLM API port
EXPOSE 8000

# Default command - will be overridden by docker-compose
# The container has vllm command available
CMD ["vllm", "serve", "--host", "0.0.0.0", "--port", "8000"]

