# Batch Queue System Documentation

**Author**: Warren Zajac | **GitHub**: [wrenegade1](https://github.com/wrenegade1)  
**Platform**: Designed and tested on NVIDIA DGX Spark (ARM64)

## Overview

The PDF to Markdown Converter API now includes a comprehensive batch job queue system with priority support, UUID tracking, and result caching.

## Features

- ✅ **Priority-based Queue**: Jobs can be assigned priority 1-9 (1=highest, 5=default, 9=lowest)
- ✅ **UUID Tracking**: Each job gets a unique UUID for tracking
- ✅ **Status Tracking**: Jobs have statuses: queued, running, completed, failed, cancelled
- ✅ **Result Caching**: Completed results are saved to disk for retrieval
- ✅ **Job Management**: List, cancel, and update priority of jobs
- ✅ **Concurrent Processing**: Configurable max concurrent jobs (default: 2)

## API Endpoints

### Submit Job for Conversion

#### POST `/convert`
Submit a PDF file for conversion.

**Query Parameters:**
- `priority` (optional, default=5): Priority level 1-9

**Request:**
```bash
curl -X POST http://localhost:8001/convert \
  -F "file=@document.pdf" \
  -F "priority=1"
```

**Response:**
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "queued",
  "message": "Job queued with priority 1",
  "priority": 1,
  "created_at": "2025-11-01T01:00:00.000000"
}
```

#### POST `/convert/from-base64`
Submit a PDF from base64 string.

**Request:**
```json
{
  "pdf_base64": "base64_encoded_pdf_string",
  "priority": 5,
  "max_pages": 50
}
```

### Check Job Status

#### GET `/jobs/{job_id}`
Get the status and details of a specific job.

**Response:**
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "priority": 1,
  "filename": "document.pdf",
  "pages": 10,
  "created_at": "2025-11-01T01:00:00.000000",
  "started_at": "2025-11-01T01:00:05.000000",
  "completed_at": "2025-11-01T01:01:30.000000",
  "processing_time": 85.5,
  "error": null,
  "markdown": "# Document Content..."
}
```

### List All Jobs

#### GET `/jobs`
List all jobs grouped by status.

**Response:**
```json
{
  "running": [
    {
      "job_id": "...",
      "status": "running",
      "priority": 1,
      ...
    }
  ],
  "queued": [
    {
      "job_id": "...",
      "status": "queued",
      "priority": 5,
      ...
    }
  ],
  "completed": [...],
  "failed": [...],
  "total": 25
}
```

### Get Job Result

#### GET `/jobs/{job_id}/result`
Get the markdown result of a completed job.

**Response:**
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "markdown": "# Document Content...",
  "pages": 10
}
```

### Cancel Job

#### DELETE `/jobs/{job_id}`
Cancel a queued or running job.

**Response:**
```json
{
  "message": "Job 550e8400-e29b-41d4-a716-446655440000 cancelled",
  "status": "cancelled"
}
```

### Update Job Priority

#### PATCH `/jobs/{job_id}/priority`
Update the priority of a queued job.

**Request:**
```json
{
  "priority": 1
}
```

**Response:**
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "queued",
  "message": "Priority updated from 5 to 1",
  "priority": 1,
  "created_at": "2025-11-01T01:00:00.000000"
}
```

## Priority Levels

- **1-2**: Highest priority - Process first
- **3-4**: High priority
- **5**: Default/Medium priority (default if not specified)
- **6-7**: Low priority
- **8-9**: Lowest priority - Process last

## Job Statuses

- **queued**: Job is waiting in the queue
- **running**: Job is currently being processed
- **completed**: Job finished successfully
- **failed**: Job encountered an error
- **cancelled**: Job was cancelled by user

## Result Caching

Completed job results are automatically cached to disk at:
- Path: `/tmp/pdf2md/cache/{job_id}.md`
- Format: Plain text Markdown
- Retention: Results persist until manually deleted or system cleanup

## Configuration

Environment variables:
- `MAX_CONCURRENT_JOBS`: Maximum number of jobs to process simultaneously (default: 2)
- `CACHE_DIR`: Directory for caching results (default: `/tmp/pdf2md/cache`)
- `JOBS_DIR`: Directory for job metadata (default: `/tmp/pdf2md/jobs`)

## Example Workflow

```bash
# 1. Submit a high-priority job
JOB_ID=$(curl -s -X POST http://localhost:8001/convert \
  -F "file=@document.pdf" \
  -F "priority=1" | jq -r '.job_id')

echo "Job ID: $JOB_ID"

# 2. Check status
curl http://localhost:8001/jobs/$JOB_ID | jq

# 3. Wait for completion (poll status)
while true; do
  STATUS=$(curl -s http://localhost:8001/jobs/$JOB_ID | jq -r '.status')
  echo "Status: $STATUS"
  if [ "$STATUS" = "completed" ] || [ "$STATUS" = "failed" ]; then
    break
  fi
  sleep 2
done

# 4. Get result
curl http://localhost:8001/jobs/$JOB_ID/result | jq -r '.markdown' > output.md

# 5. List all jobs
curl http://localhost:8001/jobs | jq
```

## Error Handling

- Jobs that fail will have `status: "failed"` and include an `error` field
- Failed jobs can be queried via `/jobs` endpoint under the `failed` list
- Results are not cached for failed jobs

## Notes

- Job metadata is persisted to disk for recovery after restarts
- The queue uses a heap-based priority queue for efficient priority-based processing
- Maximum concurrent jobs can be adjusted based on GPU memory and model capacity

