# PDF to Markdown Converter API
# ARM64 compatible Docker image
# Using NVIDIA CUDA runtime base for consistency (GPU not required but using NVIDIA ecosystem)
# Reference: https://catalog.ngc.nvidia.com/orgs/nvidia/containers/cuda

FROM nvcr.io/nvidia/cuda:12.4.0-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1

# Install system dependencies
# Note: This service doesn't require GPU - it makes HTTP calls to vLLM server
# Using NVIDIA base for consistency with the vLLM service
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    python3-dev \
    poppler-utils \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip3 install --no-cache-dir --upgrade pip && \
    pip3 install --no-cache-dir -r requirements.txt

# Copy application code
COPY app.py .

# Expose port
EXPOSE 8001

# Run the application
# Note: This service doesn't require GPU - it makes HTTP calls to vLLM server
CMD ["python3", "app.py"]

