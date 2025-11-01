#!/bin/bash
# Test script for PDF to Markdown Converter API
# Usage: ./test_api.sh [pdf_file] [priority]
#   pdf_file: PDF file to convert (default: test.pdf)
#   priority: Job priority 1-9 (default: 5)

set -e

API_URL="http://localhost:8001"
VLLM_URL="http://localhost:8000"

# Spinner animation function
spinner() {
    local pid=$1
    local delay=0.1
    local spinstr='|/-\'
    while [ "$(ps a | awk '{print $1}' | grep $pid)" ]; do
        local temp=${spinstr#?}
        printf " [%c]  " "$spinstr"
        local spinstr=$temp${spinstr%"$temp"}
        sleep $delay
        printf "\b\b\b\b\b\b"
    done
    printf "    \b\b\b\b"
}

# Simple spinner for status updates
show_spinner() {
    local chars="/-\|"
    while true; do
        for char in $(echo $chars | grep -o .); do
            printf "\r   $1 [%s]" "$char"
            sleep 0.2
        done
    done
}

# Get command line arguments
PDF_FILE="${1:-test.pdf}"
PRIORITY="${2:-5}"
OUTPUT_FILE="${PDF_FILE%.pdf}.md"

echo "=== Testing PDF to Markdown Converter API ==="
echo "PDF File: ${PDF_FILE}"
echo "Priority: ${PRIORITY}"
echo "Output File: ${OUTPUT_FILE}"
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

# Test 5: Convert PDF (if PDF file exists)
if [ -f "${PDF_FILE}" ]; then
    echo "5. Testing PDF conversion with batch queue..."
    echo "   Submitting job for: ${PDF_FILE}"
    
    # Validate priority
    if ! [[ "${PRIORITY}" =~ ^[1-9]$ ]]; then
        echo "   ⚠️  Invalid priority '${PRIORITY}', using default 5"
        PRIORITY=5
    fi
    
    # Submit job and get job ID
    JOB_RESPONSE=$(curl -s -X POST "${API_URL}/convert" \
        -F "file=@${PDF_FILE}" \
        -F "priority=${PRIORITY}")
    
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
        
        # Wait a moment before first check
        echo -n "   Waiting before first check"
        for i in {1..5}; do
            echo -n "."
            sleep 0.2
        done
        echo ""
        
        # Poll for job completion with faster refresh
        MAX_WAIT=600  # Maximum 10 minutes (in seconds)
        REFRESH_INTERVAL=0.5  # Refresh every 0.5 seconds
        WAIT_COUNT=0  # Counter for iterations (not time)
        STATUS=""
        START_TIME=$(date +%s)
        SPINNER_CHARS=("⠋" "⠙" "⠹" "⠸" "⠼" "⠴" "⠦" "⠧" "⠇" "⠏")
        SPINNER_INDEX=0
        
        # Calculate max iterations based on timeout and refresh interval
        MAX_ITERATIONS=$(echo "scale=0; $MAX_WAIT / $REFRESH_INTERVAL" | bc 2>/dev/null || echo $((MAX_WAIT * 2)))
        
        echo "   Monitoring job status (refreshing every ${REFRESH_INTERVAL}s, max ${MAX_WAIT}s)..."
        echo ""
        
        while [ $WAIT_COUNT -lt $MAX_ITERATIONS ]; do
            STATUS_RESPONSE=$(curl -s "${API_URL}/jobs/${JOB_ID}")
            STATUS=$(echo "$STATUS_RESPONSE" | jq -r '.status // "unknown"')
            CURRENT_TIME=$(date +%s)
            ELAPSED=$((CURRENT_TIME - START_TIME))
            
            # Calculate actual wait time from start
            ACTUAL_WAIT=$((CURRENT_TIME - START_TIME))
            
            # Rotate spinner
            SPINNER=${SPINNER_CHARS[$SPINNER_INDEX]}
            SPINNER_INDEX=$(((SPINNER_INDEX + 1) % ${#SPINNER_CHARS[@]}))
            
            # Show animated status with spinner
            printf "\r   %s [%02d:%02d] Status: %-10s" "$SPINNER" $((ELAPSED / 60)) $((ELAPSED % 60)) "$STATUS"
            
            # Show additional info if available
            if [ "$STATUS" = "running" ]; then
                PAGES=$(echo "$STATUS_RESPONSE" | jq -r '.pages // "processing..."')
                printf " (pages: %s)" "$PAGES"
            fi
            
            if [ "$STATUS" = "completed" ]; then
                COMPLETION_TIME=$(date +%s)
                TOTAL_TIME=$((COMPLETION_TIME - START_TIME))
                echo ""
                echo ""
                echo "   ✅ Job completed!"
                
                # Get detailed job info
                PROCESSING_TIME=$(echo "$STATUS_RESPONSE" | jq -r '.processing_time // "N/A"')
                PAGES=$(echo "$STATUS_RESPONSE" | jq -r '.pages // "N/A"')
                
                echo "   Job details:"
                echo "   - Total time: ${TOTAL_TIME}s"
                if [ "$PROCESSING_TIME" != "N/A" ] && [ "$PROCESSING_TIME" != "null" ]; then
                    echo "   - Processing time: ${PROCESSING_TIME}s"
                    if [ "$PAGES" != "N/A" ] && [ "$PAGES" != "null" ]; then
                        PAGES_PER_SEC=$(echo "scale=2; $PAGES / $PROCESSING_TIME" | bc 2>/dev/null || echo "N/A")
                        echo "   - Processing rate: ${PAGES_PER_SEC} pages/sec"
                    fi
                fi
                echo "   - Pages: ${PAGES}"
                echo ""
                echo "   Full job details:"
                echo "$STATUS_RESPONSE" | jq .
                echo ""
                
                # Get the markdown result
                echo -n "   Retrieving markdown result"
                for i in {1..3}; do
                    echo -n "."
                    sleep 0.2
                done
                echo ""
                
                RESULT_RESPONSE=$(curl -s "${API_URL}/jobs/${JOB_ID}/result")
                
                if echo "$RESULT_RESPONSE" | jq -e '.markdown' > /dev/null 2>&1; then
                    MARKDOWN=$(echo "$RESULT_RESPONSE" | jq -r '.markdown')
                    RESULT_PAGES=$(echo "$RESULT_RESPONSE" | jq -r '.pages')
                    
                    # Calculate tokens per second if we have token info
                    # (Note: Token info would need to come from vLLM API response)
                    MARKDOWN_LENGTH=${#MARKDOWN}
                    ESTIMATED_TOKENS=$((MARKDOWN_LENGTH / 4))  # Rough estimate: ~4 chars per token
                    
                    echo "   ✅ Retrieved result (${RESULT_PAGES} pages)"
                    
                    if [ "$PROCESSING_TIME" != "N/A" ] && [ "$PROCESSING_TIME" != "null" ]; then
                        TOKENS_PER_SEC=$(echo "scale=2; $ESTIMATED_TOKENS / $PROCESSING_TIME" | bc 2>/dev/null || echo "N/A")
                        echo "   - Estimated tokens: ~${ESTIMATED_TOKENS}"
                        echo "   - Tokens/second: ~${TOKENS_PER_SEC}"
                    fi
                    
                    echo ""
                    echo "   Markdown preview (first 500 chars):"
                    echo "$MARKDOWN" | head -c 500
                    echo "..."
                    echo ""
                    
                    # Save full result to file with appropriate name
                    echo "$MARKDOWN" > "${OUTPUT_FILE}"
                    echo "   ✅ Full markdown saved to ${OUTPUT_FILE}"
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
            
            # Wait before next check (very fast refresh)
            sleep $REFRESH_INTERVAL
            WAIT_COUNT=$((WAIT_COUNT + 1))
            
            # Check actual elapsed time for timeout
            CURRENT_CHECK_TIME=$(date +%s)
            ACTUAL_ELAPSED=$((CURRENT_CHECK_TIME - START_TIME))
            if [ $ACTUAL_ELAPSED -ge $MAX_WAIT ]; then
                break
            fi
            
            # Clear the line for next update
            printf "\033[K"
        done
        
        if [ "$STATUS" != "completed" ] && [ "$STATUS" != "failed" ] && [ "$STATUS" != "cancelled" ]; then
            FINAL_TIME=$(date +%s)
            ACTUAL_WAIT_TIME=$((FINAL_TIME - START_TIME))
            echo ""
            echo "   ⚠️  Timeout waiting for job completion (waited ${ACTUAL_WAIT_TIME}s / ${MAX_WAIT}s max)"
            echo "   Final status: ${STATUS}"
            echo "   Check manually: curl ${API_URL}/jobs/${JOB_ID}"
        fi
    fi
    echo ""
else
    echo "5. Skipping PDF conversion test (${PDF_FILE} not found)"
    echo "   Usage: ./test_api.sh [pdf_file] [priority]"
    echo "   Example: ./test_api.sh document.pdf 1"
    echo "   Example: ./test_api.sh test.pdf 5"
fi

echo "=== Tests Complete ==="

