"""
PDF to Markdown Conversion API with Batch Queue System
Converts PDF documents to Markdown using vision-language model via OpenAI-compatible API
Supports priority-based job queue with UUID tracking and result caching

Author: Warren Zajac
GitHub: https://github.com/wrenegade1
Platform: Designed and tested on NVIDIA DGX Spark (ARM64)
"""

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List, Dict
import base64
import io
import os
import logging
import uuid
import json
import heapq
import asyncio
from datetime import datetime
from enum import Enum
import httpx
import pdf2image
from PIL import Image
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Configuration
API_BASE_URL = os.getenv("VLLM_API_BASE_URL", "http://localhost:8000/v1")
API_KEY = os.getenv("VLLM_API_KEY", "")
MODEL_NAME = os.getenv("VLLM_MODEL_NAME", "Qwen/Qwen2.5-VL-7B-Instruct")
MAX_PAGES = int(os.getenv("MAX_PAGES", "50"))
TEMP_DIR = os.getenv("TEMP_DIR", "/tmp/pdf2md")
CACHE_DIR = os.getenv("CACHE_DIR", "/tmp/pdf2md/cache")
JOBS_DIR = os.getenv("JOBS_DIR", "/tmp/pdf2md/jobs")
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB limit
MAX_CONCURRENT_JOBS = int(os.getenv("MAX_CONCURRENT_JOBS", "2"))  # Process 2 jobs at a time

# Development mode check (enable Swagger UI only in development)
ENVIRONMENT = os.getenv("ENVIRONMENT", "production").lower()
IS_DEVELOPMENT = ENVIRONMENT in ["development", "dev", "debug"]

# Create directories
os.makedirs(TEMP_DIR, exist_ok=True)
os.makedirs(CACHE_DIR, exist_ok=True)
os.makedirs(JOBS_DIR, exist_ok=True)

# Configure FastAPI with conditional docs (Swagger UI only in development)
app = FastAPI(
    title="PDF to Markdown Converter API",
    description="Converts PDF documents to Markdown using vision-language models with batch queue support",
    version="2.0.0",
    docs_url="/docs" if IS_DEVELOPMENT else None,  # Swagger UI only in development
    redoc_url="/redoc" if IS_DEVELOPMENT else None  # ReDoc only in development
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Job Status Enum
class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

# Job Storage
class Job:
    def __init__(self, job_id: str, pdf_bytes: bytes, priority: int = 5, 
                 max_pages: Optional[int] = None, filename: Optional[str] = None):
        self.job_id = job_id
        self.pdf_bytes = pdf_bytes
        self.priority = priority
        self.max_pages = max_pages
        self.filename = filename or "unknown.pdf"
        self.status = JobStatus.QUEUED
        self.created_at = datetime.now()
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        self.error: Optional[str] = None
        self.pages: Optional[int] = None
        self.processing_time: Optional[float] = None
        
    def __lt__(self, other):
        """For priority queue - lower priority number = higher priority"""
        return self.priority < other.priority
    
    def to_dict(self) -> Dict:
        """Convert job to dictionary"""
        return {
            "job_id": self.job_id,
            "status": self.status.value,
            "priority": self.priority,
            "filename": self.filename,
            "pages": self.pages,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "processing_time": self.processing_time,
            "error": self.error
        }
    
    def save_metadata(self):
        """Save job metadata to disk"""
        metadata_path = Path(JOBS_DIR) / f"{self.job_id}.json"
        with open(metadata_path, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)

# Global job storage
jobs: Dict[str, Job] = {}  # job_id -> Job
priority_queue: List[Job] = []  # Priority queue (heapq)
queue_lock = asyncio.Lock()
worker_tasks: Dict[str, asyncio.Task] = {}  # job_id -> Task

def convert_pdf_to_images(pdf_bytes: bytes) -> List[Image.Image]:
    """Convert PDF bytes to list of PIL Images"""
    try:
        images = pdf2image.convert_from_bytes(
            pdf_bytes,
            dpi=200,
            fmt='PNG'
        )
        return images
    except Exception as e:
        logger.error(f"Error converting PDF to images: {str(e)}")
        raise HTTPException(
            status_code=400,
            detail=f"Failed to convert PDF to images: {str(e)}"
        )

def image_to_base64(image: Image.Image) -> str:
    """Convert PIL Image to base64 string"""
    buffered = io.BytesIO()
    image.save(buffered, format="PNG")
    img_base64 = base64.b64encode(buffered.getvalue()).decode('utf-8')
    return f"data:image/png;base64,{img_base64}"

async def call_vision_api(page_images: List[Image.Image], page_number: int) -> str:
    """Call the vision-language model API to extract text from images"""
    try:
        image_contents = []
        for img in page_images:
            img_base64 = image_to_base64(img)
            image_contents.append({
                "type": "image_url",
                "image_url": {
                    "url": img_base64
                }
            })

        text_content = {
            "type": "text",
            "text": """Please analyze this PDF page and convert it to clean, well-structured Markdown format. 
Preserve the document structure including:
- Headers and their hierarchy
- Paragraphs and line breaks
- Lists (bulleted and numbered)
- Tables (as Markdown tables when possible)
- Code blocks if present
- Emphasis (bold, italic)

Output only the Markdown content, without any explanation or commentary."""
        }

        messages_content = [text_content] + image_contents

        headers = {
            "Content-Type": "application/json"
        }
        if API_KEY:
            headers["Authorization"] = f"Bearer {API_KEY}"

        payload = {
            "model": MODEL_NAME,
            "messages": [
                {
                    "role": "user",
                    "content": messages_content
                }
            ],
            "temperature": 0.1,
            "max_tokens": 4096
        }

        async with httpx.AsyncClient(timeout=300.0) as client:
            response = await client.post(
                f"{API_BASE_URL}/chat/completions",
                headers=headers,
                json=payload
            )
            response.raise_for_status()
            result = response.json()

        if "choices" in result and len(result["choices"]) > 0:
            content = result["choices"][0]["message"]["content"]
            return content.strip()
        else:
            raise ValueError("Invalid API response format")

    except httpx.HTTPStatusError as e:
        logger.error(f"API HTTP error: {e.response.status_code} - {e.response.text}")
        raise HTTPException(
            status_code=502,
            detail=f"Vision API error: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Error calling vision API: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process page {page_number}: {str(e)}"
        )

def save_result(job_id: str, markdown: str):
    """Save conversion result to disk cache"""
    cache_path = Path(CACHE_DIR) / f"{job_id}.md"
    with open(cache_path, 'w', encoding='utf-8') as f:
        f.write(markdown)
    logger.info(f"Result cached for job {job_id} at {cache_path}")

def load_result(job_id: str) -> Optional[str]:
    """Load conversion result from disk cache"""
    cache_path = Path(CACHE_DIR) / f"{job_id}.md"
    if cache_path.exists():
        with open(cache_path, 'r', encoding='utf-8') as f:
            return f.read()
    return None

async def process_pdf_to_markdown(job: Job) -> tuple[str, int]:
    """Process PDF and convert to Markdown"""
    start_time = datetime.now()
    
    logger.info(f"Job {job.job_id}: Converting PDF to images...")
    images = convert_pdf_to_images(job.pdf_bytes)
    
    if not images:
        raise HTTPException(status_code=400, detail="PDF appears to be empty or corrupted")
    
    page_limit = job.max_pages or MAX_PAGES
    if len(images) > page_limit:
        logger.warning(f"Job {job.job_id}: PDF has {len(images)} pages, limiting to {page_limit}")
        images = images[:page_limit]
    
    logger.info(f"Job {job.job_id}: Processing {len(images)} pages...")
    
    markdown_parts = []
    
    for i, image in enumerate(images, 1):
        logger.info(f"Job {job.job_id}: Processing page {i}/{len(images)}...")
        try:
            page_markdown = await call_vision_api([image], i)
            markdown_parts.append(f"## Page {i}\n\n{page_markdown}\n\n")
        except Exception as e:
            logger.error(f"Job {job.job_id}: Error processing page {i}: {str(e)}")
            markdown_parts.append(f"## Page {i}\n\n*[Error processing this page: {str(e)}]*\n\n")
    
    full_markdown = "\n".join(markdown_parts)
    processing_time = (datetime.now() - start_time).total_seconds()
    logger.info(f"Job {job.job_id}: Conversion completed in {processing_time:.2f} seconds")
    
    return full_markdown, len(images)

async def process_job(job: Job):
    """Process a single job"""
    try:
        job.status = JobStatus.RUNNING
        job.started_at = datetime.now()
        job.save_metadata()
        logger.info(f"Job {job.job_id}: Started processing")
        
        markdown, num_pages = await process_pdf_to_markdown(job)
        
        job.pages = num_pages
        job.completed_at = datetime.now()
        if job.started_at:
            job.processing_time = (job.completed_at - job.started_at).total_seconds()
        
        # Save result to cache
        save_result(job.job_id, markdown)
        
        job.status = JobStatus.COMPLETED
        job.save_metadata()
        logger.info(f"Job {job.job_id}: Completed successfully")
        
    except Exception as e:
        job.status = JobStatus.FAILED
        job.error = str(e)
        job.completed_at = datetime.now()
        if job.started_at:
            job.processing_time = (job.completed_at - job.started_at).total_seconds()
        job.save_metadata()
        logger.error(f"Job {job.job_id}: Failed with error: {str(e)}", exc_info=True)
    finally:
        # Clean up worker task
        if job.job_id in worker_tasks:
            del worker_tasks[job.job_id]

async def job_worker():
    """Worker coroutine that processes jobs from the queue"""
    while True:
        job = None
        async with queue_lock:
            if priority_queue and len(worker_tasks) < MAX_CONCURRENT_JOBS:
                job = heapq.heappop(priority_queue)
        
        if job:
            task = asyncio.create_task(process_job(job))
            worker_tasks[job.job_id] = task
            await task
        else:
            await asyncio.sleep(1)  # Wait before checking again

# Start worker task
@app.on_event("startup")
async def startup_event():
    """Start worker on application startup"""
    asyncio.create_task(job_worker())
    logger.info(f"Job worker started (max concurrent jobs: {MAX_CONCURRENT_JOBS})")

# Pydantic Models
class ConversionRequest(BaseModel):
    pdf_base64: Optional[str] = None
    pdf_url: Optional[str] = None
    output_format: Optional[str] = "markdown"
    include_images: Optional[bool] = False
    max_pages: Optional[int] = None
    priority: int = Field(default=5, ge=1, le=9, description="Priority (1=highest, 9=lowest, 5=default)")

class JobResponse(BaseModel):
    job_id: str
    status: str
    message: str
    priority: int
    created_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    processing_time: Optional[float] = None

class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    priority: int
    filename: str
    pages: Optional[int] = None
    created_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    processing_time: Optional[float] = None
    error: Optional[str] = None
    markdown: Optional[str] = None  # Only included if completed

class JobListResponse(BaseModel):
    running: List[Dict]
    queued: List[Dict]
    completed: List[Dict]
    failed: List[Dict]
    total: int

class PriorityUpdateRequest(BaseModel):
    priority: int = Field(ge=1, le=9, description="Priority (1=highest, 9=lowest)")

# API Endpoints
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    api_status = "unknown"
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            headers = {}
            if API_KEY:
                headers["Authorization"] = f"Bearer {API_KEY}"
            response = await client.get(f"{API_BASE_URL.replace('/v1', '')}/health")
            api_status = "available" if response.status_code == 200 else "error"
    except Exception as e:
        api_status = f"error: {str(e)}"
    
    async with queue_lock:
        total_jobs = len(jobs)
        running = len([j for j in jobs.values() if j.status == JobStatus.RUNNING])
        queued = len([j for j in jobs.values() if j.status == JobStatus.QUEUED])
    
    return {
        "status": "healthy",
        "vision_api": {
            "url": API_BASE_URL,
            "status": api_status,
            "model": MODEL_NAME
        },
        "queue": {
            "total_jobs": total_jobs,
            "running": running,
            "queued": queued,
            "max_concurrent": MAX_CONCURRENT_JOBS
        },
        "timestamp": datetime.now().isoformat()
    }

@app.post("/convert", response_model=JobResponse)
async def convert_pdf(file: UploadFile = File(...), priority: int = 5):
    """Submit PDF file for conversion (returns job UUID)"""
    if not file.filename or not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="File must be a PDF")
    
    if priority < 1 or priority > 9:
        raise HTTPException(status_code=400, detail="Priority must be between 1 and 9")
    
    pdf_bytes = await file.read()
    
    if len(pdf_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size is {MAX_FILE_SIZE / 1024 / 1024}MB"
        )
    
    job_id = str(uuid.uuid4())
    job = Job(job_id, pdf_bytes, priority=priority, filename=file.filename)
    jobs[job_id] = job
    job.save_metadata()
    
    async with queue_lock:
        heapq.heappush(priority_queue, job)
    
    logger.info(f"Job {job_id} queued with priority {priority}")
    
    return JobResponse(
        job_id=job_id,
        status=job.status.value,
        message=f"Job queued with priority {priority}",
        priority=priority,
        created_at=job.created_at.isoformat()
    )

@app.post("/convert/from-base64", response_model=JobResponse)
async def convert_from_base64(request: ConversionRequest):
    """Submit PDF from base64 for conversion (returns job UUID)"""
    if not request.pdf_base64:
        raise HTTPException(status_code=400, detail="pdf_base64 is required")
    
    priority = request.priority if request.priority else 5
    
    try:
        pdf_bytes = base64.b64decode(request.pdf_base64)
        
        if len(pdf_bytes) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"File too large. Maximum size is {MAX_FILE_SIZE / 1024 / 1024}MB"
            )
        
        job_id = str(uuid.uuid4())
        job = Job(job_id, pdf_bytes, priority=priority, max_pages=request.max_pages)
        jobs[job_id] = job
        job.save_metadata()
        
        async with queue_lock:
            heapq.heappush(priority_queue, job)
        
        logger.info(f"Job {job_id} queued with priority {priority}")
        
        return JobResponse(
            job_id=job_id,
            status=job.status.value,
            message=f"Job queued with priority {priority}",
            priority=priority,
            created_at=job.created_at.isoformat()
        )
    except Exception as e:
        logger.error(f"Error creating job: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create job: {str(e)}")

@app.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    """Get status and result of a job"""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    result = job.to_dict()
    
    # Load markdown if completed
    if job.status == JobStatus.COMPLETED:
        markdown = load_result(job_id)
        result["markdown"] = markdown
    
    return JobStatusResponse(**result)

@app.get("/jobs", response_model=JobListResponse)
async def list_jobs():
    """List all jobs grouped by status"""
    async with queue_lock:
        running = [j.to_dict() for j in jobs.values() if j.status == JobStatus.RUNNING]
        queued = [j.to_dict() for j in jobs.values() if j.status == JobStatus.QUEUED]
        completed = [j.to_dict() for j in jobs.values() if j.status == JobStatus.COMPLETED]
        failed = [j.to_dict() for j in jobs.values() if j.status == JobStatus.FAILED]
    
    return JobListResponse(
        running=running,
        queued=queued,
        completed=completed,
        failed=failed,
        total=len(jobs)
    )

@app.delete("/jobs/{job_id}")
async def cancel_job(job_id: str):
    """Cancel a job (only if queued or running)"""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    
    if job.status == JobStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="Cannot cancel completed job")
    
    if job.status == JobStatus.CANCELLED:
        raise HTTPException(status_code=400, detail="Job already cancelled")
    
    # Cancel if running
    if job.status == JobStatus.RUNNING:
        if job_id in worker_tasks:
            worker_tasks[job_id].cancel()
            del worker_tasks[job_id]
    
    # Remove from queue
    async with queue_lock:
        if job in priority_queue:
            priority_queue.remove(job)
            heapq.heapify(priority_queue)
    
    job.status = JobStatus.CANCELLED
    job.completed_at = datetime.now()
    job.save_metadata()
    
    logger.info(f"Job {job_id} cancelled")
    
    return {"message": f"Job {job_id} cancelled", "status": job.status.value}

@app.patch("/jobs/{job_id}/priority", response_model=JobResponse)
async def update_priority(job_id: str, request: PriorityUpdateRequest):
    """Update job priority (only if queued)"""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    
    if job.status != JobStatus.QUEUED:
        raise HTTPException(
            status_code=400, 
            detail=f"Cannot update priority for job with status: {job.status.value}"
        )
    
    old_priority = job.priority
    job.priority = request.priority
    
    # Re-heapify queue with new priority
    async with queue_lock:
        if job in priority_queue:
            priority_queue.remove(job)
            heapq.heappush(priority_queue, job)
    
    job.save_metadata()
    
    logger.info(f"Job {job_id} priority updated from {old_priority} to {request.priority}")
    
    return JobResponse(
        job_id=job_id,
        status=job.status.value,
        message=f"Priority updated from {old_priority} to {request.priority}",
        priority=job.priority,
        created_at=job.created_at.isoformat()
    )

@app.get("/jobs/{job_id}/result")
async def get_job_result(job_id: str):
    """Get the markdown result of a completed job"""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    
    if job.status != JobStatus.COMPLETED:
        raise HTTPException(
            status_code=400,
            detail=f"Job is not completed. Current status: {job.status.value}"
        )
    
    markdown = load_result(job_id)
    if not markdown:
        raise HTTPException(status_code=404, detail="Result not found in cache")
    
    return {"job_id": job_id, "markdown": markdown, "pages": job.pages}

@app.get("/")
async def root():
    """Root endpoint with API information"""
    response = {
        "name": "PDF to Markdown Converter API",
        "version": "2.0.0",
        "features": [
            "Batch job queue with priority support",
            "UUID-based job tracking",
            "Result caching to disk",
            "Job management (list, cancel, priority update)"
        ],
        "endpoints": {
            "health": "/health",
            "convert": "/convert (POST, multipart/form-data, ?priority=1-9)",
            "convert_base64": "/convert/from-base64 (POST, JSON)",
            "get_job": "/jobs/{job_id} (GET)",
            "list_jobs": "/jobs (GET)",
            "cancel_job": "/jobs/{job_id} (DELETE)",
            "update_priority": "/jobs/{job_id}/priority (PATCH)",
            "get_result": "/jobs/{job_id}/result (GET)"
        },
        "priority_levels": {
            "1": "Highest priority",
            "5": "Default priority",
            "9": "Lowest priority"
        },
        "vision_api": {
            "url": API_BASE_URL,
            "model": MODEL_NAME
        }
    }
    
    # Include Swagger UI link only in development mode
    if IS_DEVELOPMENT:
        response["docs"] = {
            "swagger_ui": "/docs",
            "redoc": "/redoc"
        }
    
    return response

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
