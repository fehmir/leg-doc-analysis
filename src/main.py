# src/main.py
import os
import time
import redis
from datetime import datetime
from fastapi import FastAPI, HTTPException, UploadFile, Depends
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from src.config import settings, SUPPORTED_MIME_TYPES
from src.models import DocumentAnalysisResult, ErrorResponse, AnalysisRequest
from src.analyzer import LegalDocumentAnalyzer
from src.utils import (
    setup_logging, get_file_hash, validate_file_size, detect_mime_type,
    extract_text_from_file, clean_text, truncate_text, validate_text_content, get_page_count
)
import tempfile
from langdetect import detect

# Setup logging
logger = setup_logging()

# Initialize Redis client (optional caching)
redis_client = None
if settings.enable_caching:
    try:
        redis_client = redis.from_url(settings.redis_url, decode_responses=True)
        redis_client.ping()
        logger.info("Redis connection established")
    except Exception as e:
        logger.warning(f"Redis connection failed: {e}. Caching disabled.")
        redis_client = None

# Initialize analyzer
analyzer = LegalDocumentAnalyzer()

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events"""
    logger.info(f"Starting {settings.service_name} v{settings.service_version}")
    logger.info(f"Supported file types: {list(SUPPORTED_MIME_TYPES.keys())}")
    logger.info(f"OCR service URL: {settings.ocr_service_url}")
    logger.info(f"Caching enabled: {settings.enable_caching}")
    yield
    logger.info("Shutting down Legal Document Analysis Service")

# Create FastAPI app
app = FastAPI(
    title="Legal Document Analysis Service",
    description="Advanced analysis service for legal documents (PDF, DOCX, TXT)",
    version=settings.service_version,
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Dependency for analysis request validation
def get_analysis_request() -> AnalysisRequest:
    return AnalysisRequest()

@app.get("/")
async def root():
    """Root endpoint with service information"""
    return {
        "service": settings.service_name,
        "version": settings.service_version,
        "status": "operational",
        "supported_formats": list(SUPPORTED_MIME_TYPES.keys()),
        "endpoints": {
            "analyze": "/analyze-document",
            "health": "/health",
            "metrics": "/metrics"
        }
    }

@app.get("/health")
async def health_check():
    """Comprehensive health check"""
    health_status = {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "service": settings.service_name,
        "version": settings.service_version,
        "dependencies": {}
    }
    
    # Check OCR service
    try:
        import httpx
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{settings.ocr_service_url}/health")
            health_status["dependencies"]["ocr_service"] = {
                "status": "healthy" if response.status_code == 200 else "unhealthy",
                "response_code": response.status_code
            }
    except Exception as e:
        health_status["dependencies"]["ocr_service"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        health_status["status"] = "degraded"
    
    # Check Redis (if enabled)
    if settings.enable_caching and redis_client:
        try:
            redis_client.ping()
            health_status["dependencies"]["redis"] = {"status": "healthy"}
        except Exception as e:
            health_status["dependencies"]["redis"] = {
                "status": "unhealthy",
                "error": str(e)
            }
    
    return health_status

@app.get("/metrics")
async def get_metrics():
    """Basic metrics endpoint"""
    # In production, integrate with proper monitoring (Prometheus, etc.)
    return {
        "service": settings.service_name,
        "uptime": "N/A",  # Implement uptime tracking
        "requests_processed": "N/A",  # Implement request counting
        "cache_hit_rate": "N/A",  # Implement cache metrics
        "supported_formats": list(SUPPORTED_MIME_TYPES.keys())
    }

@app.post("/analyze-document", response_model=DocumentAnalysisResult)
async def analyze_document(
    file: UploadFile,
    analysis_request: AnalysisRequest = Depends(get_analysis_request)
):
    """
    Analyze a legal document and extract relevant information.    
    
    Supports PDF, DOCX, and TXT files.
    Returns structured analysis based on document type classification.
    """
    start_time = time.time()
    logger.info(f"Analyzing document: {file.filename}")
    
    try:
        # Read and validate file
        content = await file.read()
        file_hash = get_file_hash(content)
        
        # Check cache first (if enabled)
        cache_key = f"analysis:{file_hash}"
        if redis_client and settings.enable_caching:
            try:
                cached_result = redis_client.get(cache_key)
                if cached_result:
                    logger.info(f"Cache hit for {file.filename}")
                    import json
                    return json.loads(cached_result)
            except Exception as e:
                logger.warning(f"Cache read error: {e}")
        
        # Validate file size
        validate_file_size(content)
        
        # Detect and validate MIME type
        mime_type = detect_mime_type(content)
        logger.info(f"Detected MIME type: {mime_type}")
        # Save to temp file for page count if needed
        temp_file_path = None
        if mime_type in ["application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"]:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf" if mime_type == "application/pdf" else ".docx") as tmp:
                tmp.write(content)
                temp_file_path = tmp.name
        
        # Extract text
        logger.info("Extracting text from document...")
        extracted_text = await extract_text_from_file(content, mime_type, file.filename)
        
        # Clean and validate text
        cleaned_text = clean_text(extracted_text)
        validate_text_content(cleaned_text)
        
        logger.info(f"Extracted {len(cleaned_text.split())} words")
        
        # Perform analysis
        logger.info("Performing document analysis...")
        
        # Classify document
        doc_type, confidence = analyzer.classify_document(cleaned_text)
        logger.info(f"Classified as {doc_type} with confidence {confidence:.2f}")
        
        # Extract entities
        entities = analyzer.extract_entities(cleaned_text)
        logger.info(f"Extracted {len(entities)} entities")
        
        # Limit entities based on request
        max_entities = min(analysis_request.max_entities, settings.max_entities_returned)
        entities = entities[:max_entities]
        
        # Generate summary
        summary = analyzer.generate_summary(cleaned_text, doc_type)
        
        # --- New: NLP Enhancements ---
        from src.nlp_models import detect_language, generate_ai_summary

        # Detect language
        language = detect_language(cleaned_text)
        logger.info(f"Detected language: {language}")

        # Generate AI-based summary
        ai_summary = generate_ai_summary(
            cleaned_text,
            max_length=150,  # More concise for legal docs
            min_length=30
        )
        # --- End NLP Enhancements ---
        
        # Perform specialized analysis based on document type
        contract_analysis = None
        brief_analysis = None
        case_law_analysis = None
        regulation_analysis = None
        
        analysis_types = analysis_request.analysis_types
        if "all" in analysis_types or doc_type in analysis_types:
            if doc_type == 'contract':
                contract_analysis = analyzer.analyze_contract(cleaned_text)
                logger.info("Completed contract analysis")
            elif doc_type == 'brief':
                brief_analysis = analyzer.analyze_brief(cleaned_text)
                logger.info("Completed brief analysis")
            elif doc_type == 'case_law':
                case_law_analysis = analyzer.analyze_case_law(cleaned_text)
                logger.info("Completed case law analysis")
            elif doc_type == 'regulation':
                regulation_analysis = analyzer.analyze_regulation(cleaned_text)
                logger.info("Completed regulation analysis")
        
        # Calculate processing time
        processing_time = time.time() - start_time
        
        # Prepare text for response (truncate if needed)
        response_text = cleaned_text
        if not analysis_request.include_full_text:
            response_text = truncate_text(cleaned_text, settings.max_text_preview_length)
        
        # Create metadata
        from src.models import DocumentMetadata
        
        
        metadata = DocumentMetadata(
            filename=file.filename,
            document_type=SUPPORTED_MIME_TYPES[mime_type],
            mime_type=mime_type,
            page_count = get_page_count(temp_file_path, mime_type),
            word_count=len(cleaned_text.split()),
            processing_time=processing_time
        )
        
        # Build result
        result = DocumentAnalysisResult(
            metadata=metadata,
            document_classification=doc_type,
            confidence_score=confidence,
            extracted_text=response_text,
            contract_analysis=contract_analysis,
            brief_analysis=brief_analysis,
            case_law_analysis=case_law_analysis,
            regulation_analysis=regulation_analysis,
            key_entities=entities,
            summary=summary,
            language=language,          # new field
            ai_summary=ai_summary       # new field
        )
        
        # Cache result (if enabled)
        if redis_client and settings.enable_caching:
            try:
                # Cache for 1 hour
                cache_data = result.model_dump_json()
                redis_client.setex(cache_key, 3600, cache_data)
                logger.info(f"Result cached for {file.filename}")
            except Exception as e:
                logger.warning(f"Cache write error: {e}")
        
        logger.info(f"Successfully analyzed {file.filename} in {processing_time:.2f}s")
        return result
        
    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        logger.error(f"Analysis failed for {file.filename}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Document analysis failed: {str(e)}"
        )

@app.post("/analyze-batch")
async def analyze_batch(files: list[UploadFile]):
    """
    Analyze multiple documents in batch.
    Returns array of analysis results.
    """
    if len(files) > 10:  # Limit batch size
        raise HTTPException(
            status_code=400,
            detail="Batch size limited to 10 files"
        )
    
    # Create a default analysis request
    analysis_request = AnalysisRequest()
    results = []
    for file in files:
        try:
            # Use the same analysis logic
            result = await analyze_document(file, analysis_request)
            results.append({
                "filename": file.filename,
                "status": "success",
                "analysis": result
            })
        except Exception as e:
            logger.error(f"Batch analysis failed for {file.filename}: {str(e)}")
            results.append({
                "filename": file.filename,
                "status": "error",
                "error": str(e)
            })
    
    return {"results": results}

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Custom HTTP exception handler"""
    error_response = ErrorResponse(
        error=f"HTTP {exc.status_code}",
        detail=exc.detail
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response.model_dump()
    )

@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """General exception handler"""
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
    error_response = ErrorResponse(
        error="Internal Server Error",
        detail="An unexpected error occurred during processing"
    )
    return JSONResponse(
        status_code=500,
        content=error_response.model_dump()
    )

if __name__ == "__main__":
    import uvicorn
    
    # Ensure logs directory exists
    os.makedirs("logs", exist_ok=True)
    
    uvicorn.run(
        "src.main:app",
        host=settings.service_host,
        port=settings.service_port,
        reload=False,  # Set to True for development
        log_level=settings.log_level.lower()
    )
