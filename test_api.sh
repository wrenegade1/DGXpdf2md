#!/bin/bash
# Test script for PDF to Markdown Converter API

set -e

API_URL="http://localhost:8001"
VLLM_URL="http://localhost:8000"

echo "=== Testing PDF to Markdown Converter API ==="
echo ""

# Test 1: Health Check
echo "1. Testing API health check..."
curl -s "${API_URL}/health" | jq . || echo "Failed"
echo ""

# Test 2: vLLM Health Check
echo "2. Testing vLLM server health..."
curl -s "${VLLM_URL}/health" | jq . || echo "Failed"
echo ""

# Test 3: Root endpoint
echo "3. Testing root endpoint..."
curl -s "${API_URL}/" | jq . || echo "Failed"
echo ""

# Test 4: vLLM Models endpoint
echo "4. Testing vLLM models endpoint..."
curl -s "${VLLM_URL}/v1/models" | jq . || echo "Failed"
echo ""

# Test 5: Convert PDF (if test PDF exists)
if [ -f "test.pdf" ]; then
    echo "5. Testing PDF conversion..."
    curl -X POST "${API_URL}/convert" \
        -F "file=@test.pdf" \
        -o result.json
    cat result.json | jq .
    echo ""
else
    echo "5. Skipping PDF conversion test (test.pdf not found)"
    echo "   To test conversion, create a test.pdf file in the current directory"
fi

echo "=== Tests Complete ==="

