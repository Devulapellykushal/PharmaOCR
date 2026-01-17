🔹 Development & Code Standards (FastAPI Service)
1. Code Size & Modularity

Each Python file MUST be ≤ 400-500 lines.

Large modules MUST be split into logical, reusable submodules.

No “god files” (e.g., one massive main.py).

2. Project Structure (MANDATORY)
app/
├── main.py                 # App entrypoint (minimal)
├── api/
│   ├── v1/
│   │   ├── documents.py    # Upload & replace endpoints
│   │   ├── jobs.py         # Job status endpoint
│   │   ├── storage.py      # Storage usage endpoint
│   │   └── health.py       # /health and /ready
│
├── core/
│   ├── config.py           # Environment & settings
│   ├── logging.py          # Structured logging
│   ├── security.py         # Auth helpers (JWT validation)
│   └── startup.py          # Startup & shutdown logic
│
├── models/
│   ├── db/
│   │   ├── document.py
│   │   ├── job.py
│   │   ├── job_result.py
│   │   └── job_page.py
│   └── schemas/
│       ├── document.py     # Request/response schemas
│       ├── job.py
│       └── error.py
│
├── services/
│   ├── ocr/
│   │   ├── google.py
│   │   └── fallback.py
│   ├── structuring/
│   │   └── openai.py
│   ├── storage/
│   │   ├── local.py
│   │   ├── s3.py
│   │   ├── gcs.py
│   │   └── azure.py
│   └── jobs.py             # Job orchestration logic
│
├── repositories/
│   ├── documents.py        # DB access only
│   ├── jobs.py
│   └── results.py
│
├── workers/
│   └── processor.py        # Background job runner
│
├── utils/
│   ├── ids.py              # ID generation
│   ├── hashing.py          # File hashing
│   └── time.py
│
└── exceptions/
    └── handlers.py         # Centralized error handling

3. API Layer Rules

Routers only handle:

Request parsing

Response formatting

Authentication enforcement

No business logic inside API routes.

All endpoints MUST be versioned under /api/v1.

4. Business Logic Separation

All domain logic MUST live in services/.

Database access MUST be isolated to repositories/.

Services MUST NOT directly access the database session.

5. Background Processing

Asynchronous job execution MUST be handled by:

A dedicated worker module

Clear job state transitions

Workers MUST be idempotent and restart-safe.

6. Error Handling

All errors MUST follow the single canonical error schema.

Error mapping MUST be centralized in exceptions/handlers.py.

No raw exceptions or stack traces returned to clients.

7. Configuration & Environment

All configuration MUST be defined in core/config.py.

Environment variables MUST be validated at startup.

The service MUST fail fast on invalid configuration.

8. Performance & Reliability

Use async I/O everywhere possible.

Avoid blocking calls in request handlers.

External service calls MUST include:

Timeouts

Retries

Circuit breaker logic

9. Logging & Observability

Structured JSON logs only.

Every request MUST include a correlation ID.

Logs MUST NOT contain:

Raw OCR text

Medical data

Credentials

10. Clean Code Rules

Clear, consistent naming.

Shallow nesting.

No duplicate logic.

Minimal inline comments — only for non-obvious logic.

11. Documentation

API MUST be fully described via OpenAPI.

Each module MUST have a brief docstring.

Complex flows (job lifecycle, replacement) MUST be documented at a high level.

12. Explicit Non-Goals (OUT OF SCOPE)

UI logic

Document listing APIs

User management

Billing logic

Deployment scripts (Docker/K8s handled separately)