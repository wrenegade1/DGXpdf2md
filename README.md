# PDF to Markdown Converter API

An OpenAI-compatible API server that converts PDF documents to Markdown format using vision-language models via vLLM.

**Author**: Warren Zajac  
**GitHub**: [wrenegade1](https://github.com/wrenegade1)  
**Platform**: Designed and tested on NVIDIA DGX Spark (ARM64)  
**License**: [Apache License 2.0](LICENSE)

## Features

- 📄 **PDF Processing**: Converts PDF pages to images and extracts structured Markdown
- 🤖 **Vision-Language AI**: Uses Qwen3-VL-4B model for accurate text extraction and formatting
- 🐳 **Docker Deployment**: Fully containerized with vLLM server and API service
- 🖥️ **ARM64 Support**: Optimized for ARM64 architecture (DGX Spark)
- 🚀 **OpenAI-Compatible**: Uses standard OpenAI API format for vision requests
- 📝 **High-Quality Output**: Preserves document structure including headers, lists, tables, and formatting

## Architecture

```
┌─────────────────┐
│  PDF Upload API │  (Port 8001)
│  (FastAPI)      │
└────────┬────────┘
         │
         │ Converts PDF → Images → Base64
         │
         ▼
┌─────────────────┐
│  vLLM Server    │  (Port 8000)
│  Qwen3-VL-4B    │
│  Vision API     │
└─────────────────┘
```

## Prerequisites

- NVIDIA GPU with CUDA support (ARM64 compatible)
- Docker and Docker Compose
- NVIDIA Container Toolkit installed
- At least 8GB GPU VRAM (for 4B model)
- 16GB+ system RAM recommended

## Quick Start

1. **Clone/Navigate to the project directory:**
   ```bash
   cd /home/spark47/DGXpdf2md
   ```

2. **Set optional HuggingFace token (if model requires it):**
   ```bash
   export HUGGING_FACE_HUB_TOKEN=your_token_here
   ```

3. **Start the services:**
   ```bash
   docker-compose up -d
   ```

4. **Check service health:**
   ```bash
   # Check vLLM server
   curl http://localhost:8000/health
   
   # Check PDF converter API
   curl http://localhost:8001/health
   ```

5. **Convert a PDF:**
   ```bash
   curl -X POST http://localhost:8001/convert \
     -F "file=@your_document.pdf" \
     | jq .
   ```

## API Endpoints

### Health Check
```bash
GET /health
```
Returns service status and vision API connection info.

### Convert PDF (File Upload)
```bash
POST /convert
Content-Type: multipart/form-data

file: <PDF file>
```

Example:
```bash
curl -X POST http://localhost:8001/convert \
  -F "file=@document.pdf"
```

Response:
```json
{
  "status": "success",
  "message": "Successfully converted 5 pages",
  "markdown": "# Page 1\n\n...",
  "pages": 5,
  "processing_time": null
}
```

### Convert PDF (Base64)
```bash
POST /convert/from-base64
Content-Type: application/json

{
  "pdf_base64": "<base64_encoded_pdf>",
  "max_pages": 10,
  "output_format": "markdown"
}
```

## Configuration

### Environment Variables

**PDF Converter API:**
- `VLLM_API_BASE_URL`: vLLM server URL (default: `http://vllm-server:8000/v1`)
- `VLLM_MODEL_NAME`: Model name to use (default: `Qwen/Qwen3-VL-4B-Instruct`)
- `VLLM_API_KEY`: Optional API key for authentication
- `MAX_PAGES`: Maximum pages to process (default: 50)
- `TEMP_DIR`: Temporary directory for processing (default: `/tmp/pdf2md`)
- `ENVIRONMENT`: Environment mode (default: `production`). Set to `development`, `dev`, or `debug` to enable Swagger UI at `/docs` and ReDoc at `/redoc`

**vLLM Server:**
- `HUGGING_FACE_HUB_TOKEN`: HuggingFace token if needed
- `VLLM_MODEL`: Model to load
- `VLLM_MAX_MODEL_LEN`: Maximum context length (default: 32768)
- `VLLM_TENSOR_PARALLEL_SIZE`: Tensor parallelism (default: 1)

### Model Configuration

The service uses **Qwen3-VL-4B-Instruct** model:
- **Parameters**: 4.44B
- **Context Length**: 256,000 tokens
- **Vision Capabilities**: Advanced OCR, document understanding
- **GPU Memory**: ~8GB VRAM required

To use a different model, update the `VLLM_MODEL` environment variable and `MODEL_NAME` in the API configuration.

## Usage Examples

### Using curl

```bash
# Convert a PDF file
curl -X POST http://localhost:8001/convert \
  -F "file=@document.pdf" \
  | jq -r '.markdown' > output.md
```

### Using Python Client

A Python example client is included:

```bash
# Check API health
python3 example_client.py health

# Convert PDF
python3 example_client.py convert --input document.pdf --output output.md
```

### Using Python requests

```python
import requests

# Convert PDF file
with open('document.pdf', 'rb') as f:
    response = requests.post(
        'http://localhost:8001/convert',
        files={'file': f}
    )
    
result = response.json()
markdown = result['markdown']
```

## Development

### API Documentation (Swagger UI)

When running in development mode, the API provides interactive Swagger UI documentation:

**To enable Swagger UI:**
1. Set the `ENVIRONMENT` variable to `development`, `dev`, or `debug`
2. Access Swagger UI at: `http://localhost:8001/docs`
3. Access ReDoc at: `http://localhost:8001/redoc`

**Example:**
```bash
# Run with development mode
ENVIRONMENT=development python app.py

# Or with docker-compose
ENVIRONMENT=development docker-compose up
```

The Swagger UI allows you to:
- View all available endpoints
- See request/response schemas
- Test API endpoints directly from the browser
- View example requests and responses

**Note:** Swagger UI is automatically disabled in production mode for security.

### Run Locally (without Docker)

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Install poppler (for PDF processing):**
   ```bash
   # Ubuntu/Debian
   sudo apt-get install poppler-utils
   
   # macOS
   brew install poppler
   ```

3. **Set environment variables:**
   ```bash
   export VLLM_API_BASE_URL=http://localhost:8000/v1
   export VLLM_MODEL_NAME=Qwen/Qwen3-VL-4B-Instruct
   ```

4. **Start vLLM server** (in a separate terminal):
   ```bash
   # Follow vLLM installation and start instructions
   python -m vllm.entrypoints.openai.api_server \
     --model Qwen/Qwen3-VL-4B-Instruct \
     --port 8000
   ```

5. **Start the PDF converter API:**
   ```bash
   python app.py
   ```

### Example Client Development

The `example_client.py` requires `requests`:

```bash
pip install requests
```

## ARM64 / DGX Spark Considerations

This setup is specifically configured for ARM64 (aarch64) architecture and designed for **NVIDIA DGX Spark**:

- **Platform**: Designed and tested on NVIDIA DGX Spark
- **Architecture**: ARM64 (aarch64) optimized
- **Base Images**: Uses NVIDIA ARM64-compatible CUDA containers
- **GPU**: NVIDIA GB10 GPU support with CUDA 13.0
- **Dependencies**: All packages are ARM64 compatible

### DGX Spark Specific Notes

The system has been designed, developed, and tested specifically on:
- **NVIDIA DGX Spark** platform
- **ARM64 architecture** with CUDA 12.4+ support
- **NVIDIA GB10 GPU** for inference acceleration

All Docker containers use NVIDIA's official ARM64-compatible images:
- vLLM Server: `nvcr.io/nvidia/vllm:25.10-py3`
- PDF API: `nvcr.io/nvidia/cuda:12.4.0-runtime-ubuntu22.04`

### vLLM ARM64 Build Notes

The pre-built NVIDIA vLLM Docker image works out of the box on DGX Spark. If custom builds are needed:

1. Use NVIDIA's ARM64 CUDA base images
2. Ensure all Python packages are ARM64 compatible
3. Verify CUDA compatibility with `nvidia-smi` and PyTorch

## Troubleshooting

### vLLM Server Not Starting

- Check GPU availability: `nvidia-smi`
- Verify NVIDIA Container Toolkit: `docker run --rm --gpus all nvidia/cuda:12.4.0-base-ubuntu22.04 nvidia-smi`
- Check logs: `docker-compose logs vllm-server`

### Model Download Issues

- Set `HUGGING_FACE_HUB_TOKEN` if model is gated
- Check disk space in `~/.cache/huggingface`
- Verify model name is correct: `Qwen/Qwen3-VL-4B-Instruct`

### PDF Conversion Errors

- Ensure PDF is not corrupted
- Check file size (max 50MB default)
- Verify vLLM server is healthy: `curl http://localhost:8000/health`

### Performance Issues

- Reduce `MAX_PAGES` for large documents
- Increase GPU memory utilization in vLLM config
- Process documents in batches

## Limitations

- Maximum file size: 50MB (configurable)
- Maximum pages: 50 per document (configurable)
- Processing time depends on document complexity
- Tables may not always convert perfectly to Markdown format
- Complex layouts might require manual post-processing

## License

This project is provided as-is for document conversion purposes.

## Author & Credits

**Author**: Warren Zajac  
**GitHub**: [@wrenegade1](https://github.com/wrenegade1)  
**Platform**: NVIDIA DGX Spark (ARM64)

### Acknowledgments

- **Qwen team** for the Qwen2.5-VL and Qwen3-VL vision-language models
- **vLLM project** for efficient model serving infrastructure
- **FastAPI** for the modern web framework
- **NVIDIA** for DGX Spark platform and CUDA/container support

