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
    echo "5. Testing PDF conversion with batch queue..."
    echo "   Submitting job..."
    
    # Submit job and get job ID
    JOB_RESPONSE=$(curl -s -X POST "${API_URL}/convert" \
        -F "file=@test.pdf" \
        -F "priority=5")
    
    JOB_ID=$(echo "$JOB_RESPONSE" | jq -r '.job_id // empty')
    
    if [ -z "$JOB_ID" ]; then
        echo "   Failed to submit job. Response:"
        echo "$JOB_RESPONSE" | jq .
        echo ""
    else
        echo "   Job submitted: ${JOB_ID}"
        echo "   Job response:"
        echo "$JOB_RESPONSE" | jq .
        echo ""
        
        # Wait 30 seconds before first check
        echo "   Waiting 30 seconds before checking status..."
        sleep 30
        
        # Poll for job completion
        MAX_WAIT=300  # Maximum 5 minutes
        WAIT_TIME=0
        STATUS=""
        
        while [ $WAIT_TIME -lt $MAX_WAIT ]; do
            STATUS_RESPONSE=$(curl -s "${API_URL}/jobs/${JOB_ID}")
            STATUS=$(echo "$STATUS_RESPONSE" | jq -r '.status // "unknown"')
            
            echo "   Status check at ${WAIT_TIME}s: ${STATUS}"
            
            if [ "$STATUS" = "completed" ]; then
                echo ""
                echo "   ✅ Job completed!"
                echo "   Job details:"
                echo "$STATUS_RESPONSE" | jq .
                echo ""
                
                # Get the markdown result
                echo "   Retrieving markdown result..."
                RESULT_RESPONSE=$(curl -s "${API_URL}/jobs/${JOB_ID}/result")
                
                if echo "$RESULT_RESPONSE" | jq -e '.markdown' > /dev/null 2>&1; then
                    MARKDOWN=$(echo "$RESULT_RESPONSE" | jq -r '.markdown')
                    PAGES=$(echo "$RESULT_RESPONSE" | jq -r '.pages')
                    
                    echo "   ✅ Retrieved result (${PAGES} pages)"
                    echo ""
                    echo "   Markdown preview (first 500 chars):"
                    echo "$MARKDOWN" | head -c 500
                    echo "..."
                    echo ""
                    
                    # Save full result to file
                    echo "$MARKDOWN" > "result.md"
                    echo "   Full markdown saved to result.md"
                else
                    echo "   ⚠️  Failed to retrieve markdown:"
                    echo "$RESULT_RESPONSE" | jq .
                fi
                break
            elif [ "$STATUS" = "failed" ]; then
                echo ""
                echo "   ❌ Job failed!"
                ERROR=$(echo "$STATUS_RESPONSE" | jq -r '.error // "Unknown error"')
                echo "   Error: ${ERROR}"
                echo "$STATUS_RESPONSE" | jq .
                break
            elif [ "$STATUS" = "cancelled" ]; then
                echo ""
                echo "   ⚠️  Job was cancelled"
                echo "$STATUS_RESPONSE" | jq .
                break
            fi
            
            # Wait 10 seconds before next check
            sleep 10
            WAIT_TIME=$((WAIT_TIME + 10))
        done
        
        if [ "$STATUS" != "completed" ] && [ "$STATUS" != "failed" ] && [ "$STATUS" != "cancelled" ]; then
            echo ""
            echo "   ⚠️  Timeout waiting for job completion (waited ${MAX_WAIT}s)"
            echo "   Final status: ${STATUS}"
            echo "   Check manually: curl ${API_URL}/jobs/${JOB_ID}"
        fi
    fi
    echo ""
else
    echo "5. Skipping PDF conversion test (test.pdf not found)"
    echo "   To test conversion, create a test.pdf file in the current directory"
fi

echo "=== Tests Complete ==="

