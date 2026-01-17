"""Configuration management for the OCR service."""
import os
from typing import Literal, Optional
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # OCR Provider Configuration
    ocr_primary_provider: Literal["google_vision", "openai"] = Field(
        ..., env="OCR_PRIMARY_PROVIDER"
    )
    
    # Database Configuration
    database_url: str = Field(..., env="DATABASE_URL")
    
    # Storage Configuration
    storage_backend: Literal["local", "s3", "gcs", "azure"] = Field(
        ..., env="STORAGE_BACKEND"
    )
    storage_path: Optional[str] = Field(None, env="STORAGE_PATH")
    
    # API Keys / Credentials
    google_cloud_vision_credentials_path: Optional[str] = Field(
        None, env="GOOGLE_CLOUD_VISION_CREDENTIALS_PATH"
    )
    google_cloud_vision_api_key: Optional[str] = Field(
        None, env="GOOGLE_CLOUD_VISION_API_KEY"
    )
    openai_api_key: Optional[str] = Field(None, env="OPENAI_API_KEY")
    
    # Security
    jwt_service_secret: str = Field(..., env="JWT_SERVICE_SECRET")
    
    # Environment
    environment: str = Field("development", env="ENVIRONMENT")
    
    # Optional Configuration with Defaults
    job_retention_days: int = Field(30, env="JOB_RETENTION_DAYS")
    max_retry_count_primary: int = Field(3, env="MAX_RETRY_COUNT_PRIMARY")
    circuit_breaker_failure_threshold: int = Field(
        5, env="CIRCUIT_BREAKER_FAILURE_THRESHOLD"
    )
    circuit_breaker_cooldown_seconds: int = Field(
        60, env="CIRCUIT_BREAKER_COOLDOWN_SECONDS"
    )
    shutdown_grace_period_seconds: int = Field(
        30, env="SHUTDOWN_GRACE_PERIOD_SECONDS"
    )
    preprocessing_enabled: bool = Field(True, env="PREPROCESSING_ENABLED")
    preprocessing_quality_threshold: float = Field(
        0.8, env="PREPROCESSING_QUALITY_THRESHOLD"
    )
    
    # File Size Limits
    max_pdf_size_mb: int = 100
    max_image_size_mb: int = 20
    
    # OpenAI Configuration
    openai_model: str = Field("gpt-4o", env="OPENAI_MODEL")  # gpt-4o supports JSON mode
    openai_timeout_seconds: int = Field(120, env="OPENAI_TIMEOUT_SECONDS")
    
    # Google Cloud Vision Configuration
    google_vision_timeout_seconds: int = Field(60, env="GOOGLE_VISION_TIMEOUT_SECONDS")
    
    @field_validator("ocr_primary_provider")
    @classmethod
    def validate_providers(cls, v):
        """Validate provider values."""
        if v not in ["google_vision", "openai"]:
            raise ValueError(f"Invalid provider: {v}")
        return v
    
    @field_validator("storage_backend")
    @classmethod
    def validate_storage_backend(cls, v):
        """Validate storage backend values."""
        if v not in ["local", "s3", "gcs", "azure"]:
            raise ValueError(f"Invalid storage backend: {v}")
        return v
    
    @model_validator(mode="after")
    def validate_configuration(self):
        """Validate cross-field dependencies."""
        # Validate storage path for local backend
        if self.storage_backend == "local" and not self.storage_path:
            raise ValueError("STORAGE_PATH is required when STORAGE_BACKEND is 'local'")
        
        # Note: Google Cloud Vision credentials are now optional at startup
        # The error will be shown to users when they try to upload documents
        # This allows the server to start even without credentials configured
        
        return self
    
    model_config = {
        "env_file": ".env",
        "case_sensitive": False,
    }


# Global settings instance
settings = Settings()

