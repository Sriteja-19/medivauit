# MediVault AI architecture

## Local hybrid search
VaultSearch calls the owner-protected records search route. The API reads current encrypted Phase 11 results in PostgreSQL, applies page corrections, then passes authorized text only to app/ai/search.py. The ranker creates page-local windows up to 480 characters with 100 characters of overlap. It combines BM25 term weights (60%) with mean best token cosine similarity (40%) over normalized, boundary-marked character trigrams. Approximate matching requires a query word of at least five letters, candidate length within two letters and a cosine score of at least 0.50. All terms must match in one window. Keep the best window per page. Equal scores retain document date descending, record ID and page order.

Recomputing vectors per request avoids synchronizing another sensitive index in this pilot. No model service, learned semantics, persistent chunks or pgvector migration. Pipeline and ranker revisions accompany page evidence. The application reopens the cited version with the existing authorized extraction API and checks the page revision.
## Phase 04 browser routing
Public pages use Next.js and shared styles. The browser sends credentialed requests to FastAPI on localhost with the required origin and custom header. The dynamic account route forwards only a validated access-cookie value to the loopback session endpoint and disables caching. Missing sessions redirect to sign-in. When renewal is needed, the client shows only a checking state until FastAPI verifies the session. Web Locks serialize renewal across tabs. Backend authorization is authoritative. After authorization, the dashboard loads its private data through the self-service endpoints. The backend derives the patient from the verified session and scopes each query. The browser does not cache patient data in local storage. Profile writes use a version token to reject stale tabs.

## Phase 01 running path
```mermaid
flowchart LR
  U[User] --> W[Next.js frontend]
  W -->|Browser GET with explicit origin| A[FastAPI backend]
  A --> H[Health API]
```

Localhost ports 3000 and 8000 bind to IPv4 loopback. A client component validates health JSON with a five-second timeout, retry button and periodic refresh. FastAPI validates settings at startup, correlates requests and emits minimal structured logs. Readiness reports no external dependencies. PostgreSQL is deferred to Phase 02.

## Proposed modular monolith
One Next.js frontend serves role-specific views. A single FastAPI backend owns business rules and transactions. Domain services depend on interfaces for storage, notifications and inference. Keep authorization independent of models and browsers.

```mermaid
flowchart TD
  U[Public and portal views] --> W[Next.js]
  W --> A[FastAPI v1 validation and sessions]
  A --> P[Policy and resource checks]
  P --> D[Domain services]
  P --> L[Audit events]
  D --> R[Scoped repositories]
  R --> DB[(PostgreSQL)]
  D --> F[Private storage adapter]
  F --> Q[Quarantine]
  Q --> V[Validated versions]
  D --> J[Processing jobs]
  J --> X[Local extraction and indexing]
  X --> R
  D --> H[Authorized hybrid retrieval]
  H --> R
  H --> M[Local inference and citation validation]
  L --> DB
```

## Planned boundaries
- frontend/src/app hosts routes. components, features, hooks, lib, services and types isolate shared UI, domain screens and the API client. public contains public assets only.
- backend/app/main.py composes core, api/v1, schemas and security. modules owns auth, patients, hospitals, records, consent, caregivers, emergency, insurance, subscriptions, notifications, audit and admin. services coordinates cross-domain use cases. db, models, repositories, storage and integrations implement persistence and adapters.
- backend/app/ai separates ingestion, OCR, extraction, embeddings, retrieval, reranking, RAG, evaluation and optional agents. Add jobs only when needed. Use version references and idempotent retries. Recheck eligibility before processing or publishing results.
- Add backend/alembic, requirements, tests, scripts, frontend/tests, shared tests and .github/workflows incrementally. Do not scaffold future capabilities in advance.

## Read path
```mermaid
sequenceDiagram
  participant UI as Portal
  participant API as FastAPI
  participant DB as PostgreSQL
  participant FS as Private storage
  UI->>API: Request version by opaque ID
  API->>DB: Resolve current actor, tenant, resource and grant
  alt Missing permission or policy unavailable
    API->>DB: Record denial if available
    API-->>UI: No content
  else Authorized
    API->>DB: Persist access event and resolve internal key
    API->>FS: Read validated object
    API-->>UI: Private non-cacheable response
  end
```

If required audit persistence fails, withhold sensitive output. Validate integrity before release. AI uses authorized version IDs to constrain both keyword and vector queries, then checks evidence and permissions again before returning citations. Invalidate grants and derived caches on change. No direct browser or model access to storage.
