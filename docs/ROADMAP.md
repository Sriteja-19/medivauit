# Phase backlog and exit checks
Each row requires separate approval. Run relevant automated tests and security checks in every implementation phase. See [test strategy](TEST_REPORT.md). Phase 08 is the proposed synthetic MVP cutoff.

|Phase|Scope|Exit evidence|
|---|---|---|
|00|Inspect workspace and design system|Review requirements, diagrams, API, risks, stack and validation results|
|01|Initialize Git, folders, venv, environment example, ignores, lint, local CORS and setup guide|Both apps start, UI reads health endpoint, tests pass, disallowed origin blocked and no secrets tracked|
|02|PostgreSQL, sessions, user/patient models, repositories, Alembic and synthetic seed|Round-trip records, constraints and reversible migration on disposable database|
|03|Registration, login, reset, logout, Argon2id, tokens, mock OTP, secure cookies and MFA design|Verify expiry, throttling, rotation, replay rejection, revocation and generic recovery replies|
|04|Responsive public site, design system, API client, auth forms and routing|Keyboard and mobile login works, private routes deny anonymous access|
|05|Patient ID, profile, contacts, timeline, dashboard and settings|Unique locator, private profile and empty timeline tested with two patients|
|06|PDF, JPG and PNG vault, validation, scanning, metadata, deduplication, versioning, download and deletion|Invalid and pending files isolated, private history and owner audit verified|
|07|Organization registration, manual verification, staff invitations, MFA, roles, matching and encounter upload preparation|Unverified, inactive and foreign staff denied. No unconsented access|
|08|Central policy, requests, grant/reject, scope, expiration, revocation, history and encounter writes|Run both journeys and prove denied reads and writes across tenants and after revocation|
|09|Two trusted caregivers, acceptance, verification, dashboard and scoped alerts|Third invitation blocked even concurrently, expired and revoked access denied|
|10|Emergency simulation, contact notice, expiry and review|Exercise every decision branch including outage, weak match and abuse|
|11|Digital text, OCR, classification, dates, providers, fields, confidence and corrections|Page provenance survives retries and corrections, originals unchanged|
|12|Chunking, embeddings, filtered keyword and vector search, hybrid ranking|Measure synthetic retrieval and demonstrate no forbidden or stale results|
|13|Local answers, summaries, dates, citations, conflicts, feedback and abstention|Measure quality, latency and tokens. Test injection and unsupported clinical requests|
|14|Evaluate bounded agents and MCP only after RAG review|Prove tool allowlist, time and step limits, approval, audit and failure handling or defer|
|15|Insurance, claims, donation preferences, mock notices and ABDM research|Validate reminders and previews, no official registration or live integration claims|
|16|Configurable plans, limits, trial, mock checkout, invoice, cancellation and refund status|Signed test events processed once, expired plan retains essential access|
|17|Operations dashboard, verification, support, monitoring, privacy requests, incident response and hardening|Review privileged actions, encryption, export, retention, redaction and recovery drill|
|18|Cross-portal regression, security, AI and performance evaluation|Publish reproducible measurements, failures and release blockers|
|19|CI/CD, staging, HTTPS, private storage, backups, rollback, guides and costed hosting options|Restore and rollback demonstrated, release checklist and independent approvals required before live data|

Pricing hypotheses only, monthly INR. Basic free, Plus 99–199, clinic 3,000–8,000, hospital 15,000–50,000, enterprise negotiated. No live charges or commitments.
