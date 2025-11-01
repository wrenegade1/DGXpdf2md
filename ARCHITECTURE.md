# Architecture Overview

**Author**: Warren Zajac | **GitHub**: [wrenegade1](https://github.com/wrenegade1)  
**Platform**: Designed and tested on NVIDIA DGX Spark (ARM64)

## System Components

### 1. vLLM Server
**Purpose**: Serves the Qwen3-VL-4B vision-language model via OpenAI-compatible API

**Technology**:
- vLLM (v0.6.5+) with ARM64/NEON support
- NVIDIA CUDA runtime (12.4.0)
- Docker containerized

**Responsibilities**:
- Load Qwen3-VL-4B model into GPU memory
- Handle vision-language inference requests
- Provide OpenAI-compatible API endpoints
- Manage model context and batching

**Configuration**:
- Port: 8000
- Model: Qwen/Qwen3-VL-4B-Instruct
- Max context: 32,768 tokens
- GPU memory utilization: 90%

**API Endpoints**:
- `POST /v1/chat/completions` - Main inference endpoint
- `GET /health` - Health check

### 2. PDF to Markdown Converter API
**Purpose**: Converts PDF documents to Markdown using vision-language AI

**Technology**:
- FastAPI (Python web framework)
- pdf2image (PDF to image conversion)
- httpx (Async HTTP client)
- Docker containerized

**Responsibilities**:
- Accept PDF uploads (file or base64)
- Convert PDF pages to images
- Send images to vLLM server for text extraction
- Combine page results into final Markdown
- Handle errors and timeouts

**Configuration**:
- Port: 8001
- Max file size: 50MB
- Max pages: 50 (configurable)
- Image DPI: 200

**API Endpoints**:
- `POST /convert` - Convert PDF file
- `POST /convert/from-base64` - Convert from base64
- `GET /health` - Health check
- `GET /` - API information

## Data Flow

```
┌──────────────┐
│   PDF File   │
└──────┬───────┘
       │
       ▼
┌─────────────────────────┐
│  PDF Converter API      │
│  - Validate PDF         │
│  - Convert to Images    │  (pdf2image)
│  - Process each page    │
└──────┬──────────────────┘
       │
       │ For each page:
       │ - Convert image to base64
       │ - Create OpenAI-compatible request
       │
       ▼
┌─────────────────────────┐
│   vLLM Server           │
│   - Load images         │
│   - Run vision model    │
│   - Extract Markdown    │
└──────┬──────────────────┘
       │
       │ Markdown text
       │
       ▼
┌─────────────────────────┐
│  PDF Converter API      │
│  - Combine pages        │
│  - Return result        │
└──────┬──────────────────┘
       │
       ▼
┌──────────────┐
│   Markdown   │
└──────────────┘
```

## Request/Response Format

### PDF Conversion Request
```json
{
  "pdf_base64": "base64_encoded_pdf_data",
  "max_pages": 10,
  "output_format": "markdown"
}
```

### Vision API Request (Internal)
```json
{
  "model": "Qwen/Qwen3-VL-4B-Instruct",
  "messages": [
    {
      "role": "user",
      "content": [
        {
          "type": "text",
          "text": "Convert this PDF page to Markdown..."
        },
        {
          "type": "image_url",
          "image_url": {
            "url": "data:image/png;base64,..."
          }
        }
      ]
    }
  ],
  "temperature": 0.1,
  "max_tokens": 4096
}
```

### Conversion Response
```json
{
  "status": "success",
  "message": "Successfully converted 5 pages",
  "markdown": "# Page 1\n\n...",
  "pages": 5,
  "processing_time": null
}
```

## Error Handling

### PDF Converter Errors
- Invalid file format → 400 Bad Request
- File too large → 400 Bad Request
- PDF processing error → 400 Bad Request
- vLLM API error → 502 Bad Gateway
- Timeout → 504 Gateway Timeout

### vLLM Server Errors
- Model not found → Check model name
- GPU OOM → Reduce batch size or model size
- CUDA errors → Check GPU availability
- Model loading timeout → Increase start_period

## Performance Considerations

### Optimizations
1. **Image Quality**: 200 DPI balances quality and API payload size
2. **Processing**: Pages processed sequentially for quality (can be parallelized)
3. **Caching**: Model cached in Docker volumes
4. **Timeouts**: 5-minute timeout per page conversion

### Bottlenecks
- PDF to image conversion: ~1-2 seconds per page
- Vision API inference: ~5-15 seconds per page (depends on content)
- Network transfer: Minimal (local Docker network)

### Scaling Options
1. Parallel page processing (requires API support)
2. Batch multiple pages per API call
3. Multiple vLLM instances with load balancing
4. GPU memory optimization (quantization)

## Security Considerations

- File size limits prevent DoS
- Page limits prevent resource exhaustion
- Input validation for file types
- No persistent storage of uploaded files
- CORS configured for API access

## ARM64 / DGX Spark Specific Notes

This system is designed and tested on **NVIDIA DGX Spark**:

- **Platform**: NVIDIA DGX Spark
- **GPU**: NVIDIA GB10 with CUDA 13.0
- **Architecture**: ARM64 (aarch64) optimized
- **vLLM**: Uses NVIDIA's official vLLM container (nvcr.io/nvidia/vllm:25.10-py3)
- **CUDA Runtime**: CUDA 12.4+ compatible
- **Docker Images**: NVIDIA official ARM64 containers from NGC
- **All dependencies**: Compiled and tested for ARM64 architecture

