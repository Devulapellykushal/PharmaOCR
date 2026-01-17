"""FastAPI application entrypoint."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.logging import setup_logging
from app.core.startup import lifespan
from app.exceptions.handlers import (
    validation_exception_handler,
    database_exception_handler,
    service_unavailable_handler,
    generic_exception_handler,
)
from app.exceptions.service import ServiceUnavailableError
from app.api.v1 import documents, jobs, storage, health
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import SQLAlchemyError

# Setup logging
setup_logging()

# Create FastAPI app
app = FastAPI(
    title="OCR Service for Medical Documents",
    description="FastAPI microservice for OCR extraction and structuring of medical documents",
    version="1.0.0",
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

# Register exception handlers
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(SQLAlchemyError, database_exception_handler)
app.add_exception_handler(ServiceUnavailableError, service_unavailable_handler)
app.add_exception_handler(Exception, generic_exception_handler)

# Register API routers
app.include_router(documents.router, prefix="/api/v1", tags=["documents"])
app.include_router(jobs.router, prefix="/api/v1", tags=["jobs"])
app.include_router(storage.router, prefix="/api/v1", tags=["storage"])
app.include_router(health.router, tags=["health"])

# Register test router only in development mode
if settings.environment == "development":
    from app.api.v1 import test
    app.include_router(test.router, prefix="/api/v1", tags=["test"])


@app.get("/")
async def root():
    """Root endpoint."""
    return {"service": "OCR Service", "version": "1.0.0"}

