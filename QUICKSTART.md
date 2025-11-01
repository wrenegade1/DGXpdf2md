# Quick Start Guide

**Author**: Warren Zajac | **GitHub**: [wrenegade1](https://github.com/wrenegade1)  
**Platform**: Designed and tested on NVIDIA DGX Spark (ARM64)

## Prerequisites Check

Before starting, ensure you have:

1. **NVIDIA GPU with CUDA**: 
   ```bash
   nvidia-smi
   ```

2. **Docker and Docker Compose**:
   ```bash
   docker --version
   docker-compose --version
   ```

3. **NVIDIA Container Toolkit**:
   ```bash
   docker run --rm --gpus all nvidia/cuda:12.4.0-base-ubuntu22.04 nvidia-smi
   ```

## Step 1: Configure Environment (Optional)

If the Qwen3-VL-4B model requires authentication:

```bash
export HUGGING_FACE_HUB_TOKEN=your_token_here
```

## Step 2: Start Services

```bash
cd /home/spark47/DGXpdf2md
docker-compose up -d
```

This will:
- Build the vLLM server with Qwen3-VL-4B support
- Build the PDF converter API
- Download the model (first time only, can take several minutes)
- Start both services

## Step 3: Wait for Services to Start

Check service status:

```bash
# Watch logs
docker-compose logs -f

# Or check health
curl http://localhost:8001/health
curl http://localhost:8000/health
```

The vLLM server may take 2-5 minutes to:
- Download the model (if not cached)
- Load the model into GPU memory
- Start the API server

## Step 4: Test the API

### Quick Health Check
```bash
./test_api.sh
```

### Convert a PDF File
```bash
curl -X POST http://localhost:8001/convert \
  -F "file=@your_document.pdf" \
  | jq .
```

### Save Result to File
```bash
curl -X POST http://localhost:8001/convert \
  -F "file=@your_document.pdf" \
  -o output.json

# Extract markdown
cat output.json | jq -r '.markdown' > output.md
```

## Step 5: View Logs

```bash
# All services
docker-compose logs -f

# Just vLLM
docker-compose logs -f vllm-server

# Just API
docker-compose logs -f pdf2md-api
```

## Common Issues

### vLLM Server Not Starting

**Issue**: vLLM fails to start or model won't load

**Solutions**:
1. Check GPU memory: `nvidia-smi`
   - Qwen3-VL-4B needs ~8GB VRAM
2. Verify model name:
   ```bash
   # Check available models
   curl https://huggingface.co/api/models?search=qwen3-vl
   ```
3. Check logs for specific error:
   ```bash
   docker-compose logs vllm-server | tail -50
   ```

### Model Name Error

If you get a "model not found" error, the model name might be:
- `Qwen/Qwen3-VL-4B-Instruct`
- `Qwen/Qwen3-VL-4B`
- Or check HuggingFace for the exact name

Update `docker-compose.yml` and restart:
```bash
docker-compose down
docker-compose up -d
```

### ARM64 Build Issues

If vLLM fails to build on ARM64:

1. Try using pre-built vLLM:
   ```bash
   # Edit vllm/Dockerfile, uncomment:
   # RUN pip3 install --no-cache-dir vllm
   ```

2. Or build manually:
   ```bash
   docker exec -it pdf2md-vllm-server-1 bash
   pip install vllm --verbose
   ```

### PDF Processing Errors

**Issue**: "Failed to convert PDF to images"

**Solution**: Ensure poppler-utils is installed:
```bash
# Inside container
apt-get update && apt-get install -y poppler-utils

# Or rebuild
docker-compose build pdf2md-api
```

## Stopping Services

```bash
# Stop services
docker-compose down

# Stop and remove volumes
docker-compose down -v
```

## Using Make Commands

```bash
make build      # Build images
make up         # Start services
make down       # Stop services
make logs       # View logs
make test       # Test API
make clean      # Clean up everything
```

## Next Steps

- Review the [README.md](README.md) for full documentation
- Customize API settings in `docker-compose.yml`
- Adjust model parameters for your use case
- Integrate with your applications

