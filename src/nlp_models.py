# src/nlp_models.py
import logging
import re
from langdetect import detect
from transformers import pipeline, BartTokenizer
import torch

logger = logging.getLogger(__name__)

# Initialize tokenizer globally
tokenizer = BartTokenizer.from_pretrained("facebook/bart-large-cnn")
MAX_TOKENS = 1000  # Conservative chunk size (model max is 1024)

try:
    logger.info("Loading HuggingFace summarization pipeline (facebook/bart-large-cnn)...")
    summarizer = pipeline(
        "summarization", 
        model="facebook/bart-large-cnn",
        device=0 if torch.cuda.is_available() else -1,
        tokenizer=tokenizer
    )
    logger.info("Summarization model loaded successfully.")
except Exception as e:
    logger.error(f"Failed to load summarization model: {str(e)}")
    summarizer = None

def chunk_text(text: str, max_tokens: int = MAX_TOKENS) -> list[str]:
    """Split text into chunks that fit within the model's token limit."""
    try:
        # Clean text first
        clean_text = re.sub(r'\s+', ' ', text).strip()
        if not clean_text:
            return []
            
        # Tokenize
        tokens = tokenizer.tokenize(clean_text)
        
        # Split into chunks
        chunks = []
        for i in range(0, len(tokens), max_tokens):
            chunk = tokenizer.convert_tokens_to_string(tokens[i:i+max_tokens])
            chunks.append(chunk)
        return chunks
    except Exception as e:
        logger.error(f"Chunking failed: {str(e)}")
        return [text[:5000]]  # Fallback to simple truncation

def detect_language(text: str) -> str:
    """Detect language using langdetect."""
    try:
        return detect(text)
    except Exception as e:
        logger.warning(f"Language detection failed: {str(e)}")
        return "unknown"

def generate_ai_summary(text: str, max_length: int = 200, min_length: int = 50) -> str:
    """Generate abstractive summary using HuggingFace transformers."""
    if not text or not text.strip():
        logger.warning("Empty text received for summarization")
        return "[Empty text - no summary generated]"
    
    if not summarizer:
        logger.warning("Summarizer not available, skipping AI summary.")
        return "[AI summarization unavailable]"

    try:
        # Clean and normalize text
        clean_text = " ".join(text.split()).strip()
        if len(clean_text) < 50:
            return clean_text
            
        # Chunk the text if needed
        chunks = chunk_text(clean_text)
        if not chunks:
            return "[Text processing error]"
            
        # Handle single chunk case
        if len(chunks) == 1:
            result = summarizer(
                chunks[0],
                max_length=max_length,
                min_length=min_length,
                do_sample=False
            )
            return result[0]['summary_text']
            
        # Process chunks and combine results
        summaries = []
        for chunk in chunks:
            try:
                result = summarizer(
                    chunk,
                    max_length=max_length//len(chunks),
                    min_length=min_length//len(chunks),
                    do_sample=False
                )
                summaries.append(result[0]['summary_text'])
            except Exception as e:
                logger.warning(f"Chunk summarization failed: {str(e)}")
                continue
                
        return " ".join(summaries) if summaries else "[Chunked summarization failed]"
        
    except Exception as e:
        logger.error(f"AI summarization failed: {str(e)}", exc_info=True)
        return "[AI summarization error]"