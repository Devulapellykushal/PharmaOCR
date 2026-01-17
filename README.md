# OCR Service for Medical Documents

A production-ready FastAPI microservice for OCR extraction and structuring of medical documents with multi-language support (Telugu, Hindi, Bengali, Malayalam, Kannada, Gujarati, and more). The service uses Google Cloud Vision and OpenAI as OCR providers, with intelligent text structuring powered by GPT-4.

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Setup](#setup)
- [Configuration](#configuration)
- [API Documentation](#api-documentation)
- [Usage Examples](#usage-examples)
- [Database Migrations](#database-migrations)
- [Development](#development)
- [Deployment](#deployment)
- [Troubleshooting](#troubleshooting)

## Overview

This OCR service provides:

- **Asynchronous Document Processing**: Upload documents and process them in the background
- **Multi-Provider OCR**: Google Cloud Vision (primary) and OpenAI (fallback)
- **Intelligent Text Structuring**: GPT-4 powered extraction of structured data from OCR text
- **Multi-Language Support**: Optimized for Indic languages including Telugu, Hindi, Bengali, Malayalam, Kannada, Gujarati
- **RESTful API**: Clean, well-documented API endpoints with OpenAPI/Swagger documentation
- **Job Status Tracking**: Real-time job status updates with comprehensive metadata
- **Storage Management**: Flexible storage backends (Local, S3, GCS, Azure)
- **Production Ready**: Structured logging, health checks, error handling, and database migrations

## Features

### Core Features

- ✅ **Asynchronous Job Processing** - Background workers process OCR jobs without blocking API requests
- ✅ **Multi-Provider OCR** - Google Cloud Vision (primary) with OpenAI as fallback
- ✅ **OpenAI Structuring** - GPT-4 powered text structuring with medical field extraction
- ✅ **Multi-Language Support** - Indic languages (Telugu, Hindi, Bengali, Malayalam, Kannada, Gujarati, etc.)
- ✅ **Image Preprocessing** - Automatic image enhancement (deskewing, denoising, quality improvement)
- ✅ **PDF Support** - Multi-page PDF processing with PyMuPDF
- ✅ **Document Versioning** - Replace documents while maintaining audit trail
- ✅ **Storage Backends** - Local filesystem (with S3/GCS/Azure support planned)

### Infrastructure Features

- ✅ **PostgreSQL Database** - Normalized schema with proper indexes for performance
- ✅ **Database Migrations** - Alembic for schema version control
- ✅ **Structured Logging** - JSON logging with correlation IDs for distributed tracing
- ✅ **Error Handling** - Centralized exception handling with proper HTTP status codes
- ✅ **Health Checks** - Liveness and readiness probes for Kubernetes/container orchestration
- ✅ **JWT Authentication** - Service-to-service authentication support
- ✅ **CORS Support** - Configurable CORS middleware for web applications
- ✅ **API Documentation** - Automatic OpenAPI/Swagger documentation at `/docs`

## Architecture

### System Architecture

```
┌─────────────┐
│   Client    │
│ Application │
└──────┬──────┘
       │ HTTP/REST
       ▼
┌─────────────────────────────────────┐
│         FastAPI Application          │
│  ┌──────────────────────────────┐   │
│  │   API Endpoints (v1)         │   │
│  │  - Documents (upload/replace)│   │
│  │  - Jobs (status)             │   │
│  │  - Storage (usage)           │   │
│  └──────────────────────────────┘   │
└─────────────┬───────────────────────┘
              │
    ┌─────────┴─────────┐
    │                   │
    ▼                   ▼
┌──────────┐      ┌──────────────┐
│PostgreSQL│      │  Background  │
│ Database │      │   Workers    │
└──────────┘      └──────┬───────┘
                         │
              ┌──────────┴──────────┐
              │                     │
              ▼                     ▼
      ┌──────────────┐      ┌──────────────┐
      │ Google Cloud │      │    OpenAI    │
      │   Vision     │      │   (OCR +     │
      │    (OCR)     │      │ Structuring) │
      └──────────────┘      └──────────────┘
```

### Processing Flow

1. **Document Upload**: Client uploads document → API validates and stores file → Creates job record → Returns job_id
2. **Background Processing**: Worker picks up pending job → Preprocesses image → Runs OCR (primary/fallback) → Structures text → Stores result
3. **Status Check**: Client polls job status → Returns complete metadata including structured_message when ready

## Project Structure

```
app/
├── main.py                 # FastAPI application entrypoint
├── api/
│   └── v1/
│       ├── documents.py    # Document upload & replace endpoints
│       ├── jobs.py         # Job status endpoint
│       ├── storage.py      # Storage usage endpoint
│       ├── health.py       # Health check endpoints
│       └── test.py         # Test endpoints (development only)
├── core/
│   ├── config.py           # Configuration management (Pydantic Settings)
│   ├── database.py         # Database connection & session management
│   ├── logging.py          # Structured logging setup
│   ├── security.py         # JWT validation & user extraction
│   └── startup.py          # Application lifecycle (startup/shutdown)
├── models/
│   ├── db/                 # SQLAlchemy ORM models
│   │   ├── document.py     # Document table model
│   │   ├── job.py          # Job table model
│   │   ├── job_result.py   # Job result table model
│   │   ├── job_page.py     # Job page tracking model
│   │   └── job_tombstone.py # Soft-delete audit trail
│   └── schemas/            # Pydantic request/response schemas
│       ├── document.py     # Document API schemas
│       ├── job.py          # Job status response schema
│       ├── storage.py      # Storage usage schema
│       └── error.py        # Error response schemas
├── services/
│   ├── ocr/
│   │   ├── google.py       # Google Cloud Vision OCR service
│   │   ├── openai.py       # OpenAI Vision OCR service
│   │   └── base.py         # OCR service interface
│   ├── structuring/
│   │   ├── openai.py       # OpenAI GPT-4 structuring service
│   │   └── base.py         # Structuring service interface
│   ├── preprocessing/
│   │   ├── image.py        # Image preprocessing (deskewing, denoising)
│   │   └── __init__.py
│   ├── storage/
│   │   ├── base.py         # Storage backend interface
│   │   ├── local.py        # Local filesystem storage
│   │   ├── s3.py           # AWS S3 storage (planned)
│   │   ├── gcs.py          # Google Cloud Storage (planned)
│   │   └── azure.py        # Azure Blob Storage (planned)
│   └── jobs.py             # Job orchestration service
├── repositories/
│   ├── documents.py        # Document repository (database access)
│   ├── jobs.py             # Job repository
│   └── results.py          # Job result repository
├── workers/
│   └── processor.py        # Background job processor worker
├── utils/
│   ├── ids.py              # ID generation (job_id, document_id)
│   ├── hashing.py          # File hashing utilities
│   └── time.py             # Time utilities (UTC, timezone handling)
└── exceptions/
    ├── handlers.py         # FastAPI exception handlers
    └── service.py          # Custom exception classes
```

## Setup

### Prerequisites

- **Python 3.11 or 3.12** (Python 3.13 is not yet supported by some dependencies)
- **PostgreSQL 12+** database
- **Google Cloud Vision** service account JSON file (or API key)
- **OpenAI API** key

**⚠️ Important**: Python 3.13 is not compatible with `asyncpg` and `pydantic-core` yet. Please use Python 3.11 or 3.12.

### Installation

#### Step 1: Clone Repository (if applicable)

```bash
git clone <repository-url>
cd OCR_Client
```

#### Step 2: Create Virtual Environment

**Option A: Use the setup script (recommended)**

```bash
# Automatically detects and uses Python 3.11 or 3.12
chmod +x setup_venv.sh
./setup_venv.sh
```

**Option B: Manual setup**

```bash
# Check Python version
python3 --version  # Should be 3.11.x or 3.12.x

# Create virtual environment
python3.11 -m venv venv
# OR
python3.12 -m venv venv

# Activate virtual environment
# On macOS/Linux:
source venv/bin/activate
# On Windows:
# venv\Scripts\activate

# Verify Python version in venv
python --version  # Should show 3.11.x or 3.12.x

# Upgrade pip
pip install --upgrade pip
```

#### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

**⚠️ Troubleshooting:**
- If you get build errors, ensure you're using Python 3.11 or 3.12 (not 3.13)
- If Python 3.11/3.12 is not available, install it:
  - **macOS**: `brew install python@3.11` or `brew install python@3.12`
  - **Linux**: Use pyenv: `pyenv install 3.11.7` then `pyenv local 3.11.7`

#### Step 4: Configure Environment Variables

```bash
# Copy the example file
cp env.example .env

# Edit .env with your actual values
nano .env  # or use your preferred editor
```

Required environment variables (see [Configuration](#configuration) section for details):

- `OCR_PRIMARY_PROVIDER` - Primary OCR provider (`google_vision` or `openai`)
- `OCR_SECONDARY_PROVIDER` - Fallback OCR provider (`google_vision` or `openai`)
- `DATABASE_URL` - PostgreSQL connection string
- `STORAGE_BACKEND` - Storage backend type (`local`, `s3`, `gcs`, or `azure`)
- `STORAGE_PATH` - Required if `STORAGE_BACKEND=local`
- `GOOGLE_CLOUD_VISION_CREDENTIALS_PATH` - Path to service account JSON file
- `OPENAI_API_KEY` - OpenAI API key
- `JWT_SERVICE_SECRET` - Secret for service-to-service JWT authentication

#### Step 5: Configure Google Cloud Vision

**Option 1: Service Account (Recommended)**

```bash
# Place your service account JSON file in the project root
# Example: google_cloudvision.json

# Set the path in .env:
GOOGLE_CLOUD_VISION_CREDENTIALS_PATH=./google_cloudvision.json
```

**Option 2: API Key (Legacy Fallback)**

```bash
# Set API key in .env:
GOOGLE_CLOUD_VISION_API_KEY=your_api_key_here
```

#### Step 6: Set Up Database

```bash
# Create PostgreSQL database (if not exists)
createdb ocr_db

# Or using psql:
psql -U postgres
CREATE DATABASE ocr_db;
\q

# Run migrations (creates all tables)
alembic upgrade head
```

#### Step 7: Create Storage Directory

```bash
# Create storage directory for local storage
mkdir -p documents

# Or use absolute path (set in .env):
# mkdir -p /var/documents
```

#### Step 8: Start the Service

**Development Mode (with auto-reload):**

```bash
# Using uvicorn directly
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Or use the helper script
chmod +x run.sh
./run.sh
```

**Production Mode:**

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

The service will be available at:
- **API**: `http://localhost:8000`
- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`
- **Health Check**: `http://localhost:8000/health`

## Configuration

### Required Environment Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `OCR_PRIMARY_PROVIDER` | Primary OCR provider | `google_vision` or `openai` |
| `OCR_SECONDARY_PROVIDER` | Fallback OCR provider | `google_vision` or `openai` |
| `DATABASE_URL` | PostgreSQL connection string | `postgresql+asyncpg://user:pass@localhost:5432/dbname` |
| `STORAGE_BACKEND` | Storage backend type | `local`, `s3`, `gcs`, or `azure` |
| `STORAGE_PATH` | Storage path (required if `STORAGE_BACKEND=local`) | `./documents` or `/var/documents` |
| `OPENAI_API_KEY` | OpenAI API key | `sk-...` |
| `JWT_SERVICE_SECRET` | Secret for service-to-service JWT | `your-secret-here` |

### Google Cloud Vision Authentication

**Option 1: Service Account (Recommended)**

```bash
GOOGLE_CLOUD_VISION_CREDENTIALS_PATH=./google_cloudvision.json
```

**Option 2: API Key (Legacy Fallback)**

```bash
GOOGLE_CLOUD_VISION_API_KEY=your_api_key_here
```

### Optional Configuration (with defaults)

| Variable | Default | Description |
|----------|---------|-------------|
| `ENVIRONMENT` | `development` | Application environment (`development` or `production`) |
| `JOB_RETENTION_DAYS` | `30` | Number of days to retain job records |
| `MAX_RETRY_COUNT_PRIMARY` | `3` | Maximum retries for primary OCR provider |
| `MAX_RETRY_COUNT_SECONDARY` | `2` | Maximum retries for secondary OCR provider |
| `CIRCUIT_BREAKER_FAILURE_THRESHOLD` | `5` | Circuit breaker failure threshold |
| `CIRCUIT_BREAKER_COOLDOWN_SECONDS` | `60` | Circuit breaker cooldown period |
| `SHUTDOWN_GRACE_PERIOD_SECONDS` | `30` | Graceful shutdown period |
| `PREPROCESSING_ENABLED` | `true` | Enable image preprocessing |
| `PREPROCESSING_QUALITY_THRESHOLD` | `0.8` | Preprocessing quality threshold (0.0-1.0) |
| `OPENAI_MODEL` | `gpt-4o` | OpenAI model for structuring (`gpt-4o`, `gpt-4-turbo-preview`, or `gpt-4`) |
| `OPENAI_TIMEOUT_SECONDS` | `120` | OpenAI API timeout in seconds |
| `GOOGLE_VISION_TIMEOUT_SECONDS` | `60` | Google Vision API timeout in seconds |

## API Documentation

### Base URL

All API endpoints are prefixed with `/api/v1`:

```
http://localhost:8000/api/v1
```

### Authentication

Most endpoints require JWT authentication via the `Authorization` header:

```
Authorization: Bearer <jwt_token>
```

The JWT token should contain a `user_id` claim that identifies the user.

### Endpoints

#### 1. Upload Document

Upload a document for OCR processing.

**Endpoint:** `POST /api/v1/documents`

**Headers:**
```
Authorization: Bearer <jwt_token>
Content-Type: multipart/form-data
```

**Request Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `file` | File | Yes | Document file (PDF, JPEG, PNG, TIFF) |
| `expected_languages` | String | No | Comma-separated language codes (e.g., `"en,te,hi"`) |
| `document_type` | String | No | Document type hint (e.g., `"medical_prescription"`) |

**Response:** `201 Created`

```json
{
  "document_id": "doc_afa58f1e-df53-4e3d-a7bf-e2a0dd389374",
  "job_id": "job_3d0f58bf-b399-4599-9e1b-4de73df52ed2",
  "status": "pending",
  "estimated_completion_time": "2026-01-17T10:42:38.258619Z"
}
```

**Error Responses:**

- `400 Bad Request` - Invalid file type or missing file
- `401 Unauthorized` - Invalid or missing JWT token
- `409 Conflict` - Document already exists (use replace endpoint)
- `413 Payload Too Large` - File size exceeds limit (100MB PDF, 20MB image)
- `500 Internal Server Error` - Server error during upload

**Example:**

```bash
curl -X POST http://localhost:8000/api/v1/documents \
  -H "Authorization: Bearer <token>" \
  -F "file=@document.pdf" \
  -F "expected_languages=en,te" \
  -F "document_type=medical_prescription"
```

#### 2. Get Job Status

Get the status and results of a processing job.

**Endpoint:** `GET /api/v1/jobs/{job_id}`

**Path Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `job_id` | String | Job identifier (format: `job_<uuid>`) |

**Response:** `200 OK`

**Pending Status Response:**

```json
{
  "job_id": "job_3d0f58bf-b399-4599-9e1b-4de73df52ed2",
  "document_id": "doc_afa58f1e-df53-4e3d-a7bf-e2a0dd389374",
  "status": "pending",
  "correlation_id": "corr_12345",
  "created_at": "2026-01-17T10:30:00Z",
  "updated_at": "2026-01-17T10:30:00Z",
  "estimated_completion_time": "2026-01-17T10:42:38.258619Z"
}
```

**Processing Status Response:**

```json
{
  "job_id": "job_3d0f58bf-b399-4599-9e1b-4de73df52ed2",
  "document_id": "doc_afa58f1e-df53-4e3d-a7bf-e2a0dd389374",
  "status": "processing",
  "correlation_id": "corr_12345",
  "created_at": "2026-01-17T10:30:00Z",
  "updated_at": "2026-01-17T10:35:00Z",
  "progress_percentage": 50,
  "pages_processed": 1,
  "pages_total": 3,
  "current_step": "ocr"
}
```

**Completed Status Response:**

```json
{
  "job_id": "job_3d0f58bf-b399-4599-9e1b-4de73df52ed2",
  "document_id": "doc_afa58f1e-df53-4e3d-a7bf-e2a0dd389374",
  "status": "completed",
  "correlation_id": "corr_12345",
  "created_at": "2026-01-17T10:30:00Z",
  "updated_at": "2026-01-17T10:40:00Z",
  "structured_message": {
    "paragraph_en": "Exact English translation of document content...",
    "aicorrected": "AI-enhanced and corrected version with improved grammar...",
    "extracted_fields": {
      "patient_name": "John Doe",
      "diagnosis": "Hypertension",
      "medications": ["Lisinopril 10mg"],
      "doctor_name": "Dr. Smith"
    },
    "metadata": {
      "document_type": "medical_prescription",
      "detected_languages": ["en", "te"],
      "confidence_scores": {
        "overall": 0.95,
        "pages": [0.98, 0.92, 0.95]
      },
      "warnings": []
    }
  },
  "processing_time_ms": 12500,
  "provider_used": "google_vision",
  "pages_processed": 3
}
```

**Failed Status Response:**

```json
{
  "job_id": "job_3d0f58bf-b399-4599-9e1b-4de73df52ed2",
  "document_id": "doc_afa58f1e-df53-4e3d-a7bf-e2a0dd389374",
  "status": "failed",
  "correlation_id": "corr_12345",
  "created_at": "2026-01-17T10:30:00Z",
  "updated_at": "2026-01-17T10:35:00Z",
  "error_code": "PROCESSING_FAILED",
  "error_message": "Job processing failed",
  "error_details": {
    "provider": "google_vision",
    "reason": "API quota exceeded"
  },
  "retry_count": 3
}
```

**Error Responses:**

- `404 Not Found` - Job does not exist or invalid job_id format

**Example:**

```bash
curl http://localhost:8000/api/v1/jobs/job_3d0f58bf-b399-4599-9e1b-4de73df52ed2
```

#### 3. Replace Document

Replace an existing document with a new version.

**Endpoint:** `POST /api/v1/documents/{document_id}/replace`

**Path Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `document_id` | String | Document identifier (format: `doc_<uuid>`) |

**Headers:**
```
Authorization: Bearer <jwt_token>
Content-Type: multipart/form-data
```

**Request Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `file` | File | Yes | New document file |
| `expected_languages` | String | No | Comma-separated language codes |
| `document_type` | String | No | Document type hint |

**Response:** `201 Created`

```json
{
  "document_id": "doc_afa58f1e-df53-4e3d-a7bf-e2a0dd389374",
  "job_id": "job_new-uuid-here",
  "previous_job_id": "job_old-uuid-here",
  "status": "pending"
}
```

**Behavior:**

- Creates new document version and new processing job
- Original job marked as `replaced` (if pending/processing)
- Completed/failed jobs remain unchanged for audit trail

**Example:**

```bash
curl -X POST http://localhost:8000/api/v1/documents/doc_afa58f1e-df53-4e3d-a7bf-e2a0dd389374/replace \
  -H "Authorization: Bearer <token>" \
  -F "file=@new_document.pdf"
```

#### 4. Get Storage Usage

Get storage usage and quota information for a user.

**Endpoint:** `GET /api/v1/users/{user_id}/storage`

**Path Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `user_id` | String | User identifier (UUID) |

**Headers:**
```
Authorization: Bearer <jwt_token>
```

**Response:** `200 OK`

```json
{
  "storage": {
    "total_storage_used_bytes": 15728640,
    "storage_quota_bytes": 1073741824,
    "remaining_quota_bytes": 1058013184
  },
  "documents": {
    "document_count": 5,
    "document_quota": 100,
    "remaining_document_quota": 95
  }
}
```

**Example:**

```bash
curl http://localhost:8000/api/v1/users/123e4567-e89b-12d3-a456-426614174000/storage \
  -H "Authorization: Bearer <token>"
```

#### 5. Health Check

Check if the service is healthy.

**Endpoint:** `GET /health`

**Response:** `200 OK`

```json
{
  "status": "healthy"
}
```

**Example:**

```bash
curl http://localhost:8000/health
```

#### 6. Readiness Check

Check if the service is ready to accept requests.

**Endpoint:** `GET /ready`

**Response:** `200 OK` (if database is accessible)

**Response:** `503 Service Unavailable` (if database is not accessible)

**Example:**

```bash
curl http://localhost:8000/ready
```

### Interactive API Documentation

FastAPI automatically generates interactive API documentation:

- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`

Both interfaces allow you to:
- View all available endpoints
- See request/response schemas
- Test endpoints directly from the browser
- Download OpenAPI specification

## Usage Examples

### Complete Workflow Example

```bash
# 1. Upload a document
UPLOAD_RESPONSE=$(curl -X POST http://localhost:8000/api/v1/documents \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@medical_prescription.pdf" \
  -F "expected_languages=en,te" \
  -F "document_type=medical_prescription")

# Extract job_id from response
JOB_ID=$(echo $UPLOAD_RESPONSE | jq -r '.job_id')
echo "Job ID: $JOB_ID"

# 2. Poll for job status (until completed)
while true; do
  STATUS_RESPONSE=$(curl -s http://localhost:8000/api/v1/jobs/$JOB_ID)
  STATUS=$(echo $STATUS_RESPONSE | jq -r '.status')
  
  echo "Current status: $STATUS"
  
  if [ "$STATUS" == "completed" ]; then
    echo "Processing complete!"
    echo $STATUS_RESPONSE | jq '.structured_message'
    break
  elif [ "$STATUS" == "failed" ]; then
    echo "Processing failed!"
    echo $STATUS_RESPONSE | jq '.error_message'
    break
  fi
  
  sleep 2  # Wait 2 seconds before next poll
done
```

### Python Client Example

```python
import requests
import time
import json

BASE_URL = "http://localhost:8000/api/v1"
TOKEN = "your_jwt_token_here"

# 1. Upload document
with open("document.pdf", "rb") as f:
    files = {"file": f}
    data = {
        "expected_languages": "en,te",
        "document_type": "medical_prescription"
    }
    headers = {"Authorization": f"Bearer {TOKEN}"}
    
    response = requests.post(
        f"{BASE_URL}/documents",
        files=files,
        data=data,
        headers=headers
    )
    response.raise_for_status()
    
    result = response.json()
    job_id = result["job_id"]
    print(f"Job ID: {job_id}")

# 2. Poll for status
while True:
    response = requests.get(f"{BASE_URL}/jobs/{job_id}")
    response.raise_for_status()
    
    job_status = response.json()
    status = job_status["status"]
    
    print(f"Status: {status}")
    
    if status == "completed":
        print("Processing complete!")
        print(json.dumps(job_status["structured_message"], indent=2))
        break
    elif status == "failed":
        print(f"Processing failed: {job_status.get('error_message')}")
        break
    
    time.sleep(2)
```

## Database Migrations

### Current Migrations

- `001_initial_migration.py` - Creates all tables:
  - `documents` - Document metadata and storage information
  - `jobs` - Job tracking with status
  - `job_results` - Structured OCR output (JSONB)
  - `job_pages` - Per-page processing tracking
  - `job_tombstones` - Soft-delete audit trail

### Applying Migrations

```bash
# Apply all pending migrations
alembic upgrade head

# Apply specific migration
alembic upgrade <revision_id>
```

### Rolling Back Migrations

```bash
# Roll back one migration
alembic downgrade -1

# Roll back all migrations
alembic downgrade base
```

### Creating New Migrations

```bash
# Generate migration file (auto-detect changes)
alembic revision --autogenerate -m "Description of changes"

# Generate empty migration file (manual changes)
alembic revision -m "Description of changes"

# Then edit the generated file in alembic/versions/
```

**⚠️ Important**: Always review auto-generated migrations before applying them.

## Development

### Running in Development Mode

```bash
# Activate virtual environment
source venv/bin/activate

# Run with auto-reload (detects code changes)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Or use the helper script
./run.sh
```

### Code Style

The project follows Python PEP 8 style guidelines. Consider using:

- **Black** for code formatting: `black app/`
- **Flake8** for linting: `flake8 app/`
- **mypy** for type checking: `mypy app/`

### Testing Endpoints

Use the interactive documentation at `http://localhost:8000/docs` or curl:

```bash
# Health check
curl http://localhost:8000/health

# Upload document (requires JWT token)
curl -X POST http://localhost:8000/api/v1/documents \
  -H "Authorization: Bearer <token>" \
  -F "file=@test.pdf"

# Get job status
curl http://localhost:8000/api/v1/jobs/job_<uuid>
```

### Viewing Logs

Logs are written to stdout in JSON format with structured fields:

```bash
# View logs in real-time
tail -f /var/log/ocr-service.log

# Or if running with uvicorn, logs appear in terminal
```

## Deployment

### Production Considerations

1. **Environment Variables**: Never hardcode secrets; use environment variables
2. **HTTPS**: Use reverse proxy (nginx/Traefik) with TLS certificates
3. **Workers**: Use multiple workers for production: `uvicorn ... --workers 4`
4. **Logging**: Set up log aggregation (ELK stack, Loki, CloudWatch, etc.)
5. **Monitoring**: Monitor health endpoints (`/health`, `/ready`)
6. **Database**: Configure connection pooling in `DATABASE_URL`
7. **Rate Limiting**: Implement in upstream service or API gateway
8. **CORS**: Restrict CORS origins in production (update `allow_origins` in `main.py`)

### Docker Deployment

Create a `Dockerfile`:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create documents directory
RUN mkdir -p /app/documents

# Run migrations and start server
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4"]
```

Build and run:

```bash
# Build image
docker build -t ocr-service .

# Run container
docker run -d \
  --name ocr-service \
  -p 8000:8000 \
  --env-file .env \
  -v $(pwd)/documents:/app/documents \
  ocr-service
```

### Kubernetes Deployment

Example Kubernetes deployment configuration:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ocr-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: ocr-service
  template:
    metadata:
      labels:
        app: ocr-service
    spec:
      containers:
      - name: ocr-service
        image: ocr-service:latest
        ports:
        - containerPort: 8000
        envFrom:
        - secretRef:
            name: ocr-secrets
        - configMapRef:
            name: ocr-config
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /ready
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
```

## Troubleshooting

### Common Issues

#### 1. Python Version Issues

**Problem**: Build errors or `asyncpg` installation fails

**Solution**: Ensure you're using Python 3.11 or 3.12:

```bash
python --version  # Should show 3.11.x or 3.12.x
```

#### 2. Database Connection Errors

**Problem**: `asyncpg.exceptions.InvalidPasswordError` or connection refused

**Solution**: Check `DATABASE_URL` in `.env`:

```bash
# Verify database is running
pg_isready -h localhost -p 5432

# Test connection
psql -h localhost -p 5432 -U postgres -d ocr_db
```

#### 3. Google Cloud Vision Authentication

**Problem**: `google.auth.exceptions.DefaultCredentialsError`

**Solution**: Verify credentials path and file permissions:

```bash
# Check file exists
ls -la google_cloudvision.json

# Verify path in .env
grep GOOGLE_CLOUD_VISION_CREDENTIALS_PATH .env
```

#### 4. Storage Path Issues

**Problem**: `FileNotFoundError` or permission denied

**Solution**: Create directory and set permissions:

```bash
mkdir -p documents
chmod 755 documents
```

#### 5. Migration Errors

**Problem**: `alembic.util.exc.CommandError: Target database is not up to date`

**Solution**: Apply pending migrations:

```bash
alembic upgrade head
```

#### 6. CORS Errors (Browser)

**Problem**: CORS policy errors in browser console

**Solution**: Update CORS settings in `app/main.py` or configure in reverse proxy

#### 7. Job Status Returns Incomplete Data

**Problem**: Job status endpoint returns minimal fields

**Solution**: This has been fixed in the latest version. Ensure you're using the updated `app/api/v1/jobs.py` which always includes all available data from the database.

### Getting Help

- Check logs for detailed error messages
- Review interactive API documentation at `/docs`
- Verify environment variables are set correctly
- Ensure all services (database, storage) are accessible

## License

MIT
