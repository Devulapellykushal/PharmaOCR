# OCR System for Medical Documents - Production Specification

## 1. Overview & Scope

### 1.1 Purpose
This specification defines a FastAPI microservice that performs OCR (Optical Character Recognition) and structured extraction on medical documents supporting multiple Indic languages (Telugu, Hindi, Bengali, Malayalam, English, Kannada, Gujarati, and others).

### 1.2 Core Functionality
- Accepts medical documents (PDF, JPEG, PNG, TIFF) as input
- Performs OCR extraction using primary/secondary provider fallback
- Structures and refines raw OCR text into a standardized JSON format
- Returns structured output containing an exact English translation paragraph and dynamically extracted medical fields
- Stores documents locally for potential future model fine-tuning
- Manages asynchronous job processing with status polling

### 1.3 Explicit Non-Goals
- User-facing API (authentication, rate limiting handled by upstream Node.js service)
- Document listing or management endpoints
- Batch upload operations
- Real-time processing (synchronous responses)
- Document preview or thumbnail generation
- Webhook/notification mechanisms for job completion
- Deployment architecture, containerization details, or dependency versions
- Performance tuning, load testing, or SLA definitions
- Database migration strategies or schema evolution
- Unit, integration, or end-to-end testing requirements

## 2. Architecture

### 2.1 Processing Model
The system uses **asynchronous job processing** with a job identifier pattern. Document uploads create jobs that transition through states: `pending` → `processing` → `completed` or `failed`. Clients poll a status endpoint to retrieve results.

### 2.2 Job Lifecycle
- **pending**: Job created, queued for processing
- **processing**: OCR and/or structuring in progress
- **completed**: Valid structured output produced
- **failed**: All processing attempts exhausted or non-recoverable error
- **replaced**: Job superseded by document replacement

### 2.3 Provider Architecture
- **Primary Provider**: Google Cloud Vision (OCR) + OpenAI (structuring/refining)
- **Secondary Provider**: OpenAI (both OCR and structuring)
- Provider selection is managed via environment variables
- System MUST always use primary provider unless it fails
- Automatic fallback to secondary provider on primary failure
- Circuit breakers protect against cascading failures

### 2.4 Fallback Behavior
- Transient failures (network timeouts, 5xx responses, rate limits) trigger automatic retries with exponential backoff
- Primary provider retried up to 3 times before fallback
- Secondary provider follows same retry logic with reduced retry limit
- If OCR succeeds but structuring fails: job marked as `failed` with error message requesting user to re-upload
- If all attempts fail: job marked as `failed` with error metadata retained

## 3. API Specification

### 3.1 Endpoints

#### 3.1.1 Upload Document
**Endpoint**: `POST /api/v1/documents`

**Request**:
- Content-Type: `multipart/form-data`
- Required fields:
  - `file`: Document file (PDF, JPEG, PNG, TIFF)
- Optional fields:
  - `expected_languages`: Array of language codes
  - `document_type`: String hint (e.g., "medical_prescription", "insurance_declaration")

**Validation**:
- File type validation (synchronous, before job creation)
- File size limits:
  - PDF: Maximum 100 MB
  - Images: Maximum 20 MB
- Storage quota check (per-user, before acceptance)

**Response** (HTTP 201):
```json
{
  "document_id": "doc_<uuid>",
  "job_id": "job_<uuid>",
  "status": "pending",
  "estimated_completion_time": "2024-01-15T10:30:00Z"
}
```

**Error Responses**:
- `400 Bad Request`: Invalid file type or size
- `403 Forbidden` / `413 Payload Too Large`: Storage quota exceeded
- `429 Too Many Requests`: Rate limit exceeded (with `Retry-After` header)
- `503 Service Unavailable`: Database or storage backend unavailable

#### 3.1.2 Get Job Status
**Endpoint**: `GET /api/v1/jobs/{job_id}`

**Response** (HTTP 200):
```json
{
  "job_id": "job_<uuid>",
  "document_id": "doc_<uuid>",
  "status": "completed",
  "correlation_id": "<uuid>",
  "created_at": "2024-01-15T10:00:00Z",
  "updated_at": "2024-01-15T10:05:00Z",
  "structured_message": {
    "paragraph_en": "Exact English translation of document content...",
    "extracted_fields": {
      "patient_name": "John Doe",
      "diagnosis": "Hypertension",
      "medications": ["Lisinopril 10mg"]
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
  "provider_used": "primary",
  "pages_processed": 3,
  "pages_total": 3
}
```

**Status-Specific Fields**:
- `pending`: `estimated_completion_time`
- `processing`: `progress_percentage`, `pages_processed`, `pages_total`, `current_step`
- `completed`: `structured_message`, `processing_time_ms`, `provider_used`, `pages_processed`
- `failed`: `error_code`, `error_message`, `error_details`, `retry_count`

**Error Responses**:
- `404 Not Found`: Job does not exist
- `410 Gone`: Job purged due to retention policy (with purge timestamp)

#### 3.1.3 Replace Document
**Endpoint**: `POST /api/v1/documents/{document_id}/replace`

**Request**:
- Content-Type: `multipart/form-data`
- Required fields:
  - `file`: New document file
- Optional fields:
  - `expected_languages`: Array of language codes
  - `document_type`: String hint

**Behavior**:
- Creates new document version and new processing job
- Original job marked as `replaced` (if pending/processing)
- Completed/failed jobs remain unchanged for audit
- Returns new `job_id` and reference to previous job

**Response** (HTTP 201):
```json
{
  "document_id": "doc_<uuid>",
  "job_id": "job_<new_uuid>",
  "previous_job_id": "job_<old_uuid>",
  "status": "pending"
}
```

**Error Responses**:
- `404 Not Found`: Document does not exist or not owned by user (prevents information leakage)
- `400 Bad Request`: Invalid file
- `403 Forbidden`: Storage quota exceeded
- `429 Too Many Requests`: Rate limit exceeded

#### 3.1.4 Get Storage Usage
**Endpoint**: `GET /api/v1/users/{user_id}/storage`

**Authentication**: Required (JWT)

**Authorization**: User MUST only access their own storage usage

**Response** (HTTP 200):
```json
{
  "storage": {
    "total_storage_used_bytes": 734003200,
    "storage_quota_bytes": 1073741824,
    "remaining_quota_bytes": 339738624
  },
  "documents": {
    "document_count": 42,
    "document_quota": 100,
    "remaining_document_quota": 58
  }
}
```

**Error Responses**:
- `401 Unauthorized`: Authentication missing or invalid
- `404 Not Found`: User ID invalid or not owned by authenticated user

#### 3.1.5 Health Checks
**Endpoints**:
- `GET /health`: Liveness probe
- `GET /ready`: Readiness probe (reflects dependency availability)

### 3.2 Error Response Format
All API errors MUST follow a consistent JSON schema:

```json
{
  "error": {
    "code": "STORAGE_QUOTA_EXCEEDED",
    "message": "Storage quota exceeded. Current usage: 900MB / 1GB",
    "details": {
      "current_usage_bytes": 943718400,
      "quota_bytes": 1073741824
    },
    "correlation_id": "<uuid>"
  }
}
```

- Machine-readable `code` field
- Client-safe `message` (no stack traces or internal details)
- Optional structured `details` for validation errors
- `correlation_id` for debugging and traceability
- OCR provider errors and stack traces MUST NOT be exposed

## 4. Data Model

### 4.1 Database Schema
The system uses a **normalized relational schema** with separate tables:

#### 4.1.1 `documents` Table
Stores file metadata and storage mapping:
- `id` (UUID, primary key)
- `user_id` (UUID, indexed)
- `original_filename` (string)
- `stored_filename` (string, system-generated)
- `storage_path` (string, authoritative mapping)
- `file_size` (bigint)
- `file_hash` (string, for duplicate detection)
- `mime_type` (string)
- `uploaded_at` (timestamp)
- `created_at` (timestamp)
- `updated_at` (timestamp)

**Indexes**: `user_id`, `file_hash`, `uploaded_at`

#### 4.1.2 `jobs` Table
Tracks asynchronous processing lifecycle:
- `id` (UUID, primary key)
- `document_id` (UUID, foreign key to `documents`)
- `user_id` (UUID, indexed)
- `status` (enum: pending, processing, completed, failed, replaced)
- `provider_used` (string: primary, secondary)
- `retry_count` (integer)
- `error_details` (JSONB, nullable)
- `created_at` (timestamp)
- `updated_at` (timestamp)
- `completed_at` (timestamp, nullable)

**Indexes**: `user_id`, `document_id`, `status`, `created_at`

#### 4.1.3 `job_results` Table
Stores structured OCR output:
- `job_id` (UUID, primary key, foreign key to `jobs`)
- `structured_message` (JSONB)
- `processing_time_ms` (integer)
- `pages_processed` (integer)
- `pages_failed` (integer)
- `created_at` (timestamp)

#### 4.1.4 `job_pages` Table
Captures page-level success and confidence:
- `id` (UUID, primary key)
- `job_id` (UUID, foreign key to `jobs`)
- `page_number` (integer)
- `status` (enum: success, failed)
- `confidence_score` (float, nullable)
- `error_details` (JSONB, nullable)
- `created_at` (timestamp)

**Indexes**: `job_id`, `page_number`

#### 4.1.5 `job_tombstones` Table
Preserves minimal audit records after retention-based deletion:
- `job_id` (UUID, primary key)
- `final_status` (string)
- `purge_timestamp` (timestamp)
- `created_at` (timestamp)

**Indexes**: `purge_timestamp`

### 4.2 Identifier Strategy
- Document and job identifiers: **UUID version 4** (globally unique, non-guessable)
- API exposure: URL-safe prefixed strings (e.g., `doc_<uuid>`, `job_<uuid>`)
- Identifiers are immutable for system lifetime
- Authorization enforced independently of identifier structure

### 4.3 Retention & Tombstones
- Default retention: **30 days** (configurable)
- Purged jobs create tombstone records (job_id, final_status, purge_timestamp)
- Tombstones enable 410 Gone responses for expired jobs
- No document content or extracted data retained after purge

## 5. Processing Pipeline

### 5.1 OCR Stage

#### 5.1.1 Image Preprocessing
- Applied conditionally based on document quality metrics
- Operations: orientation correction, deskewing, noise reduction, contrast enhancement
- Skipped for high-quality inputs
- Enabled by default, configurable via system-level settings

#### 5.1.2 Language Detection
- Automatic detection via Google Cloud Vision
- Clients may optionally specify expected languages
- Multi-language documents processed at text-block level
- Each section OCR'd in its detected language
- Original languages preserved in structured output

#### 5.1.3 Multi-Page Document Handling
- Multi-page PDFs treated as single job
- Pages processed independently for OCR accuracy
- Results merged to preserve medical context
- One consolidated structured output per document

#### 5.1.4 Partial Failure Handling
- If some pages succeed and others fail: job marked as `completed` with warnings
- Failed pages reported with explicit error metadata
- Page-level confidence scores included
- Job marked as `failed` only if all pages fail

### 5.2 Structuring Stage

#### 5.2.1 OpenAI Integration
- Uses **GPT-4-class models only** (GPT-3.5 not permitted)
- **Structured outputs** (function calling) to guarantee schema compliance
- Templated, parameterized prompt (not ad-hoc construction)

#### 5.2.2 Prompt Structure
**Required Inputs**:
- Raw OCR text from successfully processed pages
- Detected languages (array)
- Document type hint (if provided)

**Optional Inputs**:
- Page count and page-level notes

**Core Instructions**:
- Output MUST be valid JSON conforming to provided schema
- `paragraph_en` field MUST be exact English translation (no summarization, paraphrasing, inference, or omission)
- Preserve meaning, medical terminology, ordering, and structure
- Dynamic fields extracted only if explicitly present in OCR text
- All output fields in English (even if source is multilingual)
- No original-language text in output

**Medical Domain Constraints**:
- Do not infer diagnoses, medications, or values not explicitly stated
- Preserve numeric values exactly (dosages, dates, quantities)
- Do not normalize or "correct" medical terminology
- Do not add disclaimers, explanations, or commentary

#### 5.2.3 Structured Output Schema
```json
{
  "paragraph_en": "Exact English translation preserving document structure...",
  "extracted_fields": {
    "patient_name": "John Doe",
    "diagnosis": "Hypertension",
    "medications": ["Lisinopril 10mg"],
    "physician_name": "Dr. Smith",
    "date": "2024-01-15"
  },
  "metadata": {
    "document_type": "medical_prescription",
    "detected_languages": ["en", "te"],
    "confidence_scores": {
      "overall": 0.95,
      "pages": [0.98, 0.92, 0.95]
    },
    "warnings": ["Page 2 had low confidence"]
  }
}
```

- `paragraph_en`: Required, exact English translation
- `extracted_fields`: Dynamic, includes only fields present in source
- `metadata`: Controlled object with document type, languages, confidence, warnings
- Raw OCR text and provider-specific details NEVER included

#### 5.2.4 Structuring Failure Handling
- If OCR succeeds but structuring fails: job marked as `failed`
- System retries structuring step bounded number of times for transient failures
- Raw OCR text NEVER returned to clients
- Job only `completed` if valid structured output produced

### 5.3 Retry Rules

#### 5.3.1 Retryable Errors
- Network timeouts
- Rate limits (429)
- 5xx responses from OCR providers
- Transient service unavailability

#### 5.3.2 Non-Retryable Errors
- Authentication errors (401, 403)
- Invalid requests (400)
- Malformed or unsupported files
- Configuration errors

#### 5.3.3 Retry Strategy
- Exponential backoff
- Primary provider: up to 3 retries before fallback
- Secondary provider: reduced retry limit
- Circuit breakers prevent cascading failures

## 6. Security & Access Control

### 6.1 Authentication
- FastAPI service is **internal microservice** (not user-facing)
- User authentication handled by upstream Node.js API
- Service-to-service calls use dedicated service credential (signed service JWT with `aud=ocr-service`)
- FastAPI validates service token on every request

### 6.2 Authorization
- **Strict user-scoped isolation**: All jobs/documents/results associated with `user_id`
- Access permitted only to owning user
- Admin roles (if any) enforced in Node.js, not FastAPI
- Replace endpoint returns 404 (not 403) for unauthorized access to prevent information leakage

### 6.3 Data Protection
- Documents encrypted at rest (object storage encryption recommended)
- Transmitted over TLS
- Data retention limits enforced
- Audit logging captures lifecycle events without storing raw medical content
- Audit logs include: actor identity (user/service), timestamps, correlation IDs

## 7. Storage & Quotas

### 7.1 Storage Backend
- Supports multiple backends: local filesystem, S3, GCS, Azure Blob
- Active backend selected via environment variable
- Local storage path configurable via environment variable (never hardcoded)
- Service creates storage directory at startup if missing
- Validates write access at startup, fails fast if misconfigured

### 7.2 Storage Path Structure
- **Flat namespace** under root documents directory
- No user-based or hierarchical subdirectories
- Unique, opaque filename: system-generated (document identifier + timestamp)
- Storage path persisted in database as authoritative mapping
- Paths never derived dynamically from user metadata or original filenames

### 7.3 Duplicate Detection
- Based on: filename + file size + user_id
- Scoped per user/session
- Stored in PostgreSQL for efficient lookup
- If duplicate detected: return message asking user if they want to replace
- Replacement requires explicit confirmation via replace endpoint

### 7.4 Quota Enforcement
**Per-User Limits** (enforced in Node.js):
- Uploads: 10 per hour (burst: 2-3)
- Max concurrent jobs per user: 3-5
- Status polling: 1 per job every 5 seconds, ~60 per minute per user
- Storage quota: 1 GB per user (default)
- Document quota: 100 documents per user (default)

**Enforcement**:
- Quota checked before file validation
- Rejection includes current usage and quota information
- No automatic deletion to free space
- Storage usage endpoint provides read-only quota information

### 7.5 Orphan Cleanup & Reconciliation
- If file stored but database transaction fails: immediate rollback (delete file)
- If rollback fails: file marked for cleanup
- Reconciliation process periodically scans storage for orphaned files
- Orphaned files deleted after configurable grace period
- Files without database records never processed or exposed

## 8. Operational Concerns

### 8.1 Graceful Shutdown
- Service enters draining state on termination signal
- Immediately stops accepting new document uploads
- Continues serving in-flight requests and status queries
- Active OCR jobs allowed to complete within configurable grace period
- Jobs unable to finish within grace period: safely paused, marked for resumption after restart
- Health/readiness endpoints reflect shutdown state
- Zero data loss guarantee

### 8.2 Health & Readiness
- `GET /health`: Liveness probe (service running)
- `GET /ready`: Readiness probe (dependencies available)
- Endpoints accurately reflect dependency availability
- Used for orchestration and deployment monitoring

### 8.3 Monitoring & Metrics
- Prometheus-compatible metrics:
  - Job execution times
  - OCR provider usage
  - Error rates
  - Retry counts
- Structured logs with job/document identifiers for traceability
- Correlation IDs in all requests/responses
- User-level rate limiting, quotas, and alerting handled outside service

### 8.4 Cleanup Process
- **External process** (cron job or Kubernetes CronJob)
- Runs on fixed schedule
- Deletes only terminal-state jobs and associated documents after retention period
- Explicitly deletes corresponding files from storage
- Safeguards ensure active jobs never deleted
- Fully logged deletion operations
- FastAPI service does not perform scheduled cleanup

### 8.5 Configuration Management
- Fully configured via environment variables
- Secrets/credentials via environment variables or mounted secret files
- Critical configuration (OCR provider selection, database, storage) required and validated at startup
- Non-critical parameters (retries, preprocessing, retention) have sensible defaults
- Strict configuration validation at startup, fails fast if required config missing/invalid

### 8.6 Dependency Failure Handling
- Database unavailable: Reject requests with HTTP 503 (no queuing)
- Storage backend unavailable: Reject uploads immediately
- External OCR providers: Circuit breakers for repeated failures
- Circuit breakers recover automatically after cooldown period
- Health/readiness endpoints reflect dependency availability

### 8.7 Document Replacement During Processing
- Replacement accepted immediately if original job pending/processing
- New document version and new job created
- Original job marked as `replaced`
- In-flight operations not force-cancelled, but outputs ignored
- Replaced job never transitions to `completed`, never returns results

## 9. Non-Goals / Deferred Items

The following are explicitly **out of scope** for this specification:

- **Deployment Architecture**: Docker configuration, containerization, orchestration (Kubernetes), dependency versions
- **Performance Requirements**: Concurrent job limits, processing time SLAs, throughput targets
- **Testing Requirements**: Unit test coverage, integration test scenarios, end-to-end test specifications
- **Database Migrations**: Schema evolution strategy, migration tooling, rollback procedures
- **API Versioning Strategy**: Version negotiation, deprecation policies, backward compatibility
- **Batch Operations**: Bulk upload endpoints, batch job creation
- **Webhooks/Notifications**: Callback URLs, event publishing, job completion notifications
- **Document Management**: Listing endpoints, deletion endpoints, document search
- **Advanced Features**: Document preview, thumbnail generation, annotation support

---

## Appendix A: Environment Variables

### Required Variables
- `OCR_PRIMARY_PROVIDER`: "google_vision" or "openai"
- `OCR_SECONDARY_PROVIDER`: "google_vision" or "openai"
- `DATABASE_URL`: PostgreSQL connection string
- `STORAGE_BACKEND`: "local", "s3", "gcs", or "azure"
- `STORAGE_PATH`: Local filesystem path (if backend is "local")
- `GOOGLE_CLOUD_VISION_API_KEY`: API key for Google Cloud Vision
- `OPENAI_API_KEY`: API key for OpenAI
- `JWT_SERVICE_SECRET`: Secret for validating service-to-service JWTs

### Optional Variables (with defaults)
- `JOB_RETENTION_DAYS`: 30
- `MAX_RETRY_COUNT_PRIMARY`: 3
- `MAX_RETRY_COUNT_SECONDARY`: 2
- `CIRCUIT_BREAKER_FAILURE_THRESHOLD`: 5
- `CIRCUIT_BREAKER_COOLDOWN_SECONDS`: 60
- `SHUTDOWN_GRACE_PERIOD_SECONDS`: 30
- `PREPROCESSING_ENABLED`: true
- `PREPROCESSING_QUALITY_THRESHOLD`: 0.8

---

## Appendix B: Structured Message Schema

```json
{
  "paragraph_en": "string (required)",
  "extracted_fields": {
    "patient_name": "string | null",
    "diagnosis": "string | null",
    "medications": ["string"],
    "physician_name": "string | null",
    "date": "string | null",
    "...": "dynamic fields based on document content"
  },
  "metadata": {
    "document_type": "string | null",
    "detected_languages": ["string"],
    "confidence_scores": {
      "overall": "number",
      "pages": ["number"]
    },
    "warnings": ["string"]
  }
}
```

---

**Document Version**: 1.0  
**Last Updated**: 2024-01-15  
**Status**: Production-Ready Specification

