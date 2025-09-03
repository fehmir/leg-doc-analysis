# src/utils.py
import hashlib
import logging
import os
import tempfile
import magic
import docx
import httpx
from typing import Optional
from fastapi import HTTPException, UploadFile
from src.config import settings, SUPPORTED_MIME_TYPES
import fitz  # PyMuPDF
from docx import Document as DocxDocument

# Configure logging
def setup_logging():
    """Setup logging configuration"""
    os.makedirs("logs", exist_ok=True)
    
    logging.basicConfig(
        level=getattr(logging, settings.log_level),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler(settings.log_file),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger("LegalDocAnalysisService")

logger = setup_logging()

def get_file_hash(content: bytes) -> str:
    """Generate SHA256 hash for file content"""
    return hashlib.sha256(content).hexdigest()

def validate_file_size(content: bytes) -> None:
    """Validate file size against maximum allowed"""
    if len(content) > settings.max_file_size:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size: {settings.max_file_size / (1024*1024):.1f}MB"
        )

def detect_mime_type(content: bytes) -> str:
    """Detect MIME type of file content"""
    mime_type = magic.from_buffer(content, mime=True)
    if mime_type not in SUPPORTED_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {mime_type}. Supported: {list(SUPPORTED_MIME_TYPES.keys())}"
        )
    return mime_type

async def extract_text_from_txt(content: bytes) -> str:
    """Extract text from plain text files"""
    try:
        return content.decode('utf-8', errors='ignore')
    except Exception as e:
        logger.error(f"Failed to decode text file: {str(e)}")
        raise HTTPException(status_code=422, detail="Failed to decode text file")

async def extract_text_from_docx(content: bytes) -> str:
    """Extract text from DOCX files"""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as temp_file:
        temp_file.write(content)
        temp_file_path = temp_file.name
    
    try:
        doc = docx.Document(temp_file_path)
        paragraphs = [paragraph.text for paragraph in doc.paragraphs if paragraph.text.strip()]
        
        # Also extract table content
        tables_text = []
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join([cell.text.strip() for cell in row.cells])
                if row_text.strip():
                    tables_text.append(row_text)
        
        full_text = "\n".join(paragraphs)
        if tables_text:
            full_text += "\n\n" + "\n".join(tables_text)
        
        return full_text
    
    except Exception as e:
        logger.error(f"Failed to extract text from DOCX: {str(e)}")
        raise HTTPException(status_code=422, detail="Failed to extract text from DOCX file")
    
    finally:
        if os.path.exists(temp_file_path):
            os.unlink(temp_file_path)

async def extract_text_from_pdf(content: bytes, filename: str) -> str:
    """Extract text from PDF using OCR service"""
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:  # 5 minute timeout
            files = {"file": (filename, content, "application/pdf")}
            response = await client.post(f"{settings.ocr_service_url}/extract-text", files=files)
            
            if response.status_code == 200:
                result = response.json()
                return result.get("text", "")
            else:
                logger.error(f"OCR service returned status {response.status_code}: {response.text}")
                raise HTTPException(
                    status_code=500, 
                    detail=f"OCR service failed with status {response.status_code}"
                )
    
    except httpx.TimeoutException:
        logger.error("OCR service timeout")
        raise HTTPException(status_code=504, detail="OCR service timeout")
    except httpx.ConnectError:
        logger.error("Cannot connect to OCR service")
        raise HTTPException(status_code=503, detail="OCR service unavailable")
    except Exception as e:
        logger.error(f"OCR service error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"OCR service error: {str(e)}")

async def extract_text_from_file(content: bytes, mime_type: str, filename: str) -> str:
    """Extract text from different file types"""
    logger.info(f"Extracting text from {filename} (type: {mime_type})")
    
    if mime_type == "text/plain":
        return await extract_text_from_txt(content)
    elif mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        return await extract_text_from_docx(content)
    elif mime_type == "application/pdf":
        return await extract_text_from_pdf(content, filename)
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {mime_type}")

def clean_text(text: str) -> str:
    """Clean extracted text"""
    import re
    
    # Remove excessive whitespace
    text = re.sub(r'\s+', ' ', text)
    
    # Remove excessive newlines
    text = re.sub(r'\n\s*\n', '\n\n', text)
    
    # Remove non-printable characters except newlines and tabs
    text = ''.join(char for char in text if char.isprintable() or char in '\n\t')
    
    return text.strip()

def truncate_text(text: str, max_length: int = None) -> str:
    """Truncate text to specified length"""
    if max_length is None:
        max_length = settings.max_text_preview_length
    
    if len(text) <= max_length:
        return text
    
    # Try to truncate at a sentence boundary
    truncated = text[:max_length]
    last_period = truncated.rfind('.')
    last_newline = truncated.rfind('\n')
    
    # Use the latest sentence/paragraph boundary
    boundary = max(last_period, last_newline)
    if boundary > max_length * 0.8:  # Only if we don't lose too much content
        return text[:boundary + 1] + "..."
    
    return truncated + "..."

def get_page_count(file_path: str, mime_type: str) -> int:
    """
    Return the number of pages for PDF, or an approximation for DOCX/TXT.
    """
    try:
        if mime_type == "application/pdf":
            with fitz.open(file_path) as pdf:
                return pdf.page_count

        elif mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            doc = DocxDocument(file_path)
            # Approximation: assume 300 words per page
            word_count = sum(len(p.text.split()) for p in doc.paragraphs)
            return max(1, round(word_count / 300))

        elif mime_type == "text/plain":
            with open(file_path, encoding="utf-8") as f:
                text = f.read()
            return max(1, round(len(text.split()) / 300))

    except Exception as e:
        print(f"[WARN] Page count detection failed: {e}")
        return None

def validate_text_content(text: str) -> None:
    """Validate extracted text content"""
    if not text or not text.strip():
        raise HTTPException(
            status_code=422, 
            detail="No text content could be extracted from the document"
        )
    
    # Check for minimum meaningful content
    words = text.split()
    if len(words) < 10:
        raise HTTPException(
            status_code=422,
            detail="Document contains insufficient text content for analysis"
        )