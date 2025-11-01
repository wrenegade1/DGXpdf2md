"""
PDF to Markdown Conversion API
Converts PDF documents to Markdown using vision-language model via OpenAI-compatible API
"""

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
import base64
import io
import os
import logging
from datetime import datetime
import httpx
import pdf2image
from PIL import Image
import json

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Configuration
API_BASE_URL = os.getenv("VLLM_API_BASE_URL", "http://localhost:8000/v1")
API_KEY = os.getenv("VLLM_API_KEY", "")  # Optional API key
MODEL_NAME = os.getenv("VLLM_MODEL_NAME", "Qwen/Qwen2.5-VL-7B-Instruct")
MAX_PAGES = int(os.getenv("MAX_PAGES", "50"))  # Limit pages per PDF
TEMP_DIR = os.getenv("TEMP_DIR", "/tmp/pdf2md")
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB limit

# Create temp directory
os.makedirs(TEMP_DIR, exist_ok=True)

app = FastAPI(
    title="PDF to Markdown Converter API",
    description="Converts PDF documents to Markdown using vision-language models",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ConversionRequest(BaseModel):
    """Request model for conversion"""
    pdf_base64: Optional[str] = None
    pdf_url: Optional[str] = None
    output_format: Optional[str] = "markdown"  # markdown or json
    include_images: Optional[bool] = False
    max_pages: Optional[int] = None

class ConversionResponse(BaseModel):
    """Response model for conversion"""
    status: str
    message: str
    markdown: Optional[str] = None
    pages: Optional[int] = None
    processing_time: Optional[float] = None

def convert_pdf_to_images(pdf_bytes: bytes) -> List[Image.Image]:
    """Convert PDF bytes to list of PIL Images"""
    try:
        # Convert PDF to images using pdf2image
        images = pdf2image.convert_from_bytes(
            pdf_bytes,
            dpi=200,  # Good balance between quality and size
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
        # Convert images to base64
        image_contents = []
        for img in page_images:
            img_base64 = image_to_base64(img)
            image_contents.append({
                "type": "image_url",
                "image_url": {
                    "url": img_base64
                }
            })

        # Create the prompt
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

        # Prepare API request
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
            "temperature": 0.1,  # Lower temperature for more consistent output
            "max_tokens": 4096  # Adjust based on model capabilities
        }

        # Make API call
        async with httpx.AsyncClient(timeout=300.0) as client:
            response = await client.post(
                f"{API_BASE_URL}/chat/completions",
                headers=headers,
                json=payload
            )
            response.raise_for_status()
            result = response.json()

        # Extract the content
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

async def process_pdf_to_markdown(pdf_bytes: bytes, max_pages: Optional[int] = None) -> tuple[str, int]:
    """Process PDF and convert to Markdown"""
    start_time = datetime.now()
    
    # Convert PDF to images
    logger.info("Converting PDF to images...")
    images = convert_pdf_to_images(pdf_bytes)
    
    if not images:
        raise HTTPException(status_code=400, detail="PDF appears to be empty or corrupted")
    
    # Limit pages
    page_limit = max_pages or MAX_PAGES
    if len(images) > page_limit:
        logger.warning(f"PDF has {len(images)} pages, limiting to {page_limit}")
        images = images[:page_limit]
    
    logger.info(f"Processing {len(images)} pages...")
    
    # Process pages (you can batch multiple pages per API call if needed)
    markdown_parts = []
    
    # Process pages one at a time for better quality
    # You can adjust this to batch multiple pages if the model supports it
    for i, image in enumerate(images, 1):
        logger.info(f"Processing page {i}/{len(images)}...")
        try:
            page_markdown = await call_vision_api([image], i)
            markdown_parts.append(f"## Page {i}\n\n{page_markdown}\n\n")
        except Exception as e:
            logger.error(f"Error processing page {i}: {str(e)}")
            markdown_parts.append(f"## Page {i}\n\n*[Error processing this page: {str(e)}]*\n\n")
    
    # Combine all pages
    full_markdown = "\n".join(markdown_parts)
    
    processing_time = (datetime.now() - start_time).total_seconds()
    logger.info(f"Conversion completed in {processing_time:.2f} seconds")
    
    return full_markdown, len(images)

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    # Check if vision API is available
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
    
    return {
        "status": "healthy",
        "vision_api": {
            "url": API_BASE_URL,
            "status": api_status,
            "model": MODEL_NAME
        },
        "timestamp": datetime.now().isoformat()
    }

@app.post("/convert", response_model=ConversionResponse)
async def convert_pdf(file: UploadFile = File(...)):
    """Convert uploaded PDF file to Markdown"""
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="File must be a PDF")
    
    # Read PDF bytes
    pdf_bytes = await file.read()
    
    if len(pdf_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size is {MAX_FILE_SIZE / 1024 / 1024}MB"
        )
    
    try:
        markdown, num_pages = await process_pdf_to_markdown(pdf_bytes)
        
        return ConversionResponse(
            status="success",
            message=f"Successfully converted {num_pages} pages",
            markdown=markdown,
            pages=num_pages,
            processing_time=None  # Can be calculated if needed
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Conversion error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Conversion failed: {str(e)}")

@app.post("/convert/from-base64")
async def convert_from_base64(request: ConversionRequest):
    """Convert PDF from base64 string to Markdown"""
    if not request.pdf_base64:
        raise HTTPException(status_code=400, detail="pdf_base64 is required")
    
    try:
        # Decode base64
        pdf_bytes = base64.b64decode(request.pdf_base64)
        
        if len(pdf_bytes) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"File too large. Maximum size is {MAX_FILE_SIZE / 1024 / 1024}MB"
            )
        
        markdown, num_pages = await process_pdf_to_markdown(
            pdf_bytes,
            max_pages=request.max_pages
        )
        
        return ConversionResponse(
            status="success",
            message=f"Successfully converted {num_pages} pages",
            markdown=markdown,
            pages=num_pages
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Conversion error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Conversion failed: {str(e)}")

@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "name": "PDF to Markdown Converter API",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "convert": "/convert (POST, multipart/form-data)",
            "convert_base64": "/convert/from-base64 (POST, JSON)"
        },
        "vision_api": {
            "url": API_BASE_URL,
            "model": MODEL_NAME
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)

