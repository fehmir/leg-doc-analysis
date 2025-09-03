# src/config.py
import os
from typing import List
from pydantic_settings import BaseSettings
from pydantic import Field

class Settings(BaseSettings):
    # Service Configuration
    service_name: str = Field(default="legal-document-analysis", env="SERVICE_NAME")
    service_version: str = Field(default="1.0.0", env="SERVICE_VERSION")
    service_port: int = Field(default=8002, env="SERVICE_PORT")
    service_host: str = Field(default="0.0.0.0", env="SERVICE_HOST")
    
    # External Services
    ocr_service_url: str = Field(default="http://localhost:8001", env="OCR_SERVICE_URL")
    redis_url: str = Field(default="redis://localhost:6379/0", env="REDIS_URL")
    
    # File Processing
    max_file_size: int = Field(default=52428800, env="MAX_FILE_SIZE")  # 50MB
    supported_languages: str = Field(default="en", env="SUPPORTED_LANGUAGES")
    enable_caching: bool = Field(default=True, env="ENABLE_CACHING")
    
    # Logging
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    log_file: str = Field(default="logs/service.log", env="LOG_FILE")
    
    # Analysis Settings
    max_entities_returned: int = Field(default=50, env="MAX_ENTITIES_RETURNED")
    max_text_preview_length: int = Field(default=5000, env="MAX_TEXT_PREVIEW_LENGTH")
    summary_max_sentences: int = Field(default=5, env="SUMMARY_MAX_SENTENCES")
    
    class Config:
        env_file = ".env"
        case_sensitive = False

# Global settings instance
settings = Settings()

# Supported MIME types
SUPPORTED_MIME_TYPES = {
    "application/pdf": "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx", 
    "text/plain": "txt"
}