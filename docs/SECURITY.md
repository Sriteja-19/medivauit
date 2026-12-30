# Proposed security and privacy controls
## Platform operations pilot
See [operations guide](OPERATIONS.md) for the access matrix, incident and recovery steps, retention and limitations. Platform access requires both private operator UUID settings plus an active approved Admin membership and a current session-bound passkey. Losing the reviewed factor or its current generation removes access. The operator designation grants no clinical scope. Successful reads, exports and transitions append an operator action together with the normal outcome audit. Rejections use the outcome log. A failed audit rolls back a transition and any session revocation. No-store now also covers emergency routes.

## Local billing simulation
The authenticated account and route determine scope. The backend verifies offered terms and revision before signing an internal event with HMAC-SHA256 using a per-process random key. Synchronous delivery verifies the signature before insertion. There is no HTTP webhook or production provider. Signing and verification share one trusted process. This tests message handling only. No durable key, signature log, payment credentials or cross-process delivery.

The usual outcome audit commits with the event. Duplicate lookup follows current authorization. Account revision and request-key constraints prevent competing transitions from both applying. Only new claim checklist size uses plan status. Membership, record reads, sharing and withdrawal do not rely on payment.

## Phase 15 | Synthetic organizer
Require a patient session and owner filters independently of staff or caregiver access. Scope every claim to an owned policy and verify all document versions before insertion. Recompute eligible metadata on read. Hide deleted, superseded and non-ready versions. No access grant or file delivery results from a link. Audit through the existing transactional outcome log. Use no-store. Keep preferences private, including earlier revisions. No linkage to emergency contacts, donation registries, insurers or ABDM.

## Local synthetic answers
Recheck owner access, latest version and saved pages after inference. Commit receipt and audit together before release. Scope feedback by owner, record, version and receipt. The offline worker receives validated field lines and a normalized intent or allowlisted summary question. The server verifies selected identifiers and constructs displayed quotes. Conflicts and rejected requests bypass inference. A local process under the user account is not an OS isolation boundary.

Design requirements only. No security or compliance certification. Use synthetic records and clearly labeled simulations throughout development.

## Local PostgreSQL security checklist · 2026-12-28
Applies to the dedicated Windows development instance only. See [test evidence](TEST_REPORT.md).

- [x] Correct application credentials accepted. Session and current user matched medivault_app in medivault_dev.
- [x] Incorrect application credentials rejected with a password authentication failure.
- [x] Application role is not a superuser. Confirmed through pg_roles.
- [x] Application role has restricted privileges. CONNECT and medivault schema USAGE verified. No memberships, elevated role flags, database ownership, CREATE or TEMP privileges in the development database. Schema creation denied. Each runtime role has SELECT and INSERT on its own two tables. DDL, UPDATE, DELETE and migration metadata access were denied in test.
- [x] No applicable unsafe trust authentication. All six rules in the inspected pg_hba.conf use scram-sha-256.
- [x] PostgreSQL listens only on loopback interfaces. TCP 5432 is bound to 127.0.0.1 and ::1.
- [x] Database readiness verified with live 200, connection refusal 503 and recovery 200. Health remains independent. Responses disclose no database details.
- [x] Security documentation updated.

Local secrets live in Git-ignored plaintext backend/.env and backend/.env.test. Restrict filesystem access and exclude these files from exports. The local setup uses an interactive postgres password only for database administration. Runtime and test identities are fixed separately. Production connections are disabled. No patient lookup endpoint is exposed.

### Repeat the application login checks
From PowerShell at the workspace root run `.\backend\.venv\Scripts\python.exe scripts\check-local-db.py` without administrative credentials. Enter the application password only at the hidden local prompt. A separate connection uses one random incorrect password. A schema creation probe runs in a transaction rolled back on success. The checker expects an English authentication failure and SQLSTATE 42501 for insufficient privilege.

Use `--provision` only for approved setup of missing objects on the dedicated local instance. Existing roles and databases are left unchanged. A new role stays disabled until its SCRAM password is set. If interrupted before login is enabled, inspect the disabled role locally before recovery. Passwords are supplied to child psql processes through their temporary environment. The ignored private/pg-check.log contains status messages only.

## Local authentication · 2026-12-28
Only synthetic accounts are supported. Passwords are hashed with Argon2id (64 MiB, three passes, parallelism two). At most two password operations run concurrently per process. A missing credential uses a dummy verification. The two original sample users have no credentials.

Development challenge codes derive from a private random key, environment and random challenge UUID using HMAC-SHA256. A local operator with the key can produce a code for any local challenge. Keep private/mock-otp.key outside Git. No plaintext codes are stored in PostgreSQL. Mock delivery is disabled in production. Verification locks the challenge row and checks purpose, five-minute lifetime, one-time use and five attempts. Per-minute limits are three initiations per purpose and login, five login attempts per handle and 60 authentication POSTs per client IP. Rate buckets persist in PostgreSQL.

Opaque 32-byte random tokens travel in Secure, HttpOnly, SameSite=Strict, host-only cookies at path /. The database holds SHA-256 digests. Access lasts ten minutes and requires a live family. Refresh rotates both tokens within the original seven-day maximum. Replaying a spent refresh revokes its family. Logout revokes one family. Reset advances the credential generation, invalidates older reset proofs and revokes every family for the user. Require the exact Origin and custom preflight header on writes. Never turn off Secure for local convenience.

Authentication service outcomes and attempt counters commit together. The runtime can only insert request UUID, operation and status into auth_events. PostgreSQL assigns the timestamp. Audit failure withholds the session. Pre-handler validation and origin failures are covered by redacted request logs. No passwords, codes or raw tokens belong in logs.

### Privileged MFA design
Before staff access, require verified organization membership and a registered WebAuthn credential. Bind a single-use challenge to the authenticated user, pending session, relying party, expected origin and action. Require user verification, expire the challenge, throttle failures and record the outcome. Issue a fresh privileged session only after successful verification. Require recent step-up for sensitive actions. Recovery must verify identity independently, revoke enrolled factors and active sessions, and require supervised reenrollment. Development OTP never satisfies this requirement. See the Phase 07 local implementation below.

## Local browser controls · 2026-12-28
Use localhost for both services. Browser authentication uses credentialed fetch with redirects disabled. The server validates the session before rendering account content. The browser rechecks focus, page restoration and at one-minute intervals. Session tokens stay in HttpOnly cookies. Forms use POST and browser memory for pending challenges. No tokens, passwords or OTP values are placed in URL parameters or browser storage by the application. The local test harness uses only the synthetic test database and reads mock codes over a private subprocess pipe.

## Patient self-service · 2026-12-28
The local patient-only registration flow links one patient to each verified account. A valid, unexpired session and its linked profile are required. A UUID is a locator only. Masking is a display preference. Neither knowing the identifier nor being an emergency contact confers any access. No messages are sent. Staff roles and dependent relationships provide no patient record access.

Patient handlers reuse the transaction and insert-only event log. Failed audit writes suppress reads and roll back mutations. The app checks the owner and locks the profile before comparing the supplied version on writes. Contact queries include patient ownership. The runtime has no DELETE privilege on contacts and cannot write timeline entries. The API rejects extra profile fields and requests from unapproved origins. Store only synthetic names, dates, cities and contacts. Existing local storage is unsuitable for real health data.

## Data classification
|Class|Examples|Minimum handling|
|---|---|---|
|Public|Approved public copy and documentation|Review before publication|
|Internal|Architecture and aggregate operational metrics|Team access, check for identifying details|
|Confidential|Staff contact details, membership, billing references, security logs|Limit by role and tenant, encrypt, redact, audit exports|
|Restricted|Patient identifiers, records, consents, text, vectors, queries, citations, backups, credentials|Least privilege, isolated storage, protected transport and encryption at rest, exclude from telemetry and Git. Separate key custody from data.|

Derived data inherits source restrictions. Store Argon2id password hashes and protected OTP verifiers only. Keep refresh token digests, rotate on use and revoke the family on replay. Short-lived access tokens require active session checks. Use privileged MFA, bounded OTP attempts, rate limits and generic recovery responses. Development OTP cannot run in production. For cookies require HttpOnly, Secure, appropriate SameSite and CSRF validation. Restrict local CORS to exact origins.

## Access policy
Resolve session, current role, verified active membership, patient, resource ancestry, action, purpose, time and grant on every protected request. Deny on missing dependencies. Patient ownership allows self-service only. A patient ID, phone, QR, contact, organization role or payment provides no clinical entitlement. OTP verifies control only. Exclude Aadhaar from the prototype. Limit lookup responses and audit attempts.

Validate file size, extension, MIME and signature, isolate pending files outside the web root, scan before release, reject invalid content and verify checksums. Serve validated versions via authenticated downloads only. Allow prescriptions, lab and radiology reports, discharge summaries, bills and insurance documents in approved formats. Use scoped deduplication. No public object URLs.

Record allowed and denied operations in restricted append-only audit storage. Log minimal opaque references, never tokens, clinical text or raw request bodies. Protect outputs against script injection, use bound SQL parameters, restrict outbound requests and review dependencies. See [OWASP authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) and [file upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).

## Emergency simulation
An unconscious patient's care proceeds independently of this system. Use synthetic cases only. Every denial or outage returns to hospital procedures without data disclosure.

```mermaid
flowchart TD
  A[Arrival and independent care] --> B{Authenticated eligible staff and verified organization?}
  B -->|No| X[Deny and use hospital fallback]
  B -->|Yes| C{Approved strong match and reason?}
  C -->|No or uncertain| X
  C -->|Yes| D{Normal consent covers action?}
  D -->|Yes| E[Use normal scoped authorization and audit]
  D -->|No| F{Exception unavailable or prohibited by policy?}
  F -->|Yes or unknown| X
  F -->|No| G{Simulation enabled and all policy checks pass?}
  G -->|No| X
  G -->|Yes| H{Audit and expiry enforcement available?}
  H -->|No| X
  H -->|Yes| I[Issue minimum time-limited session]
  I --> J[Recheck and log each read]
  J --> K[Notify approved contacts when permitted]
  K --> L[Expire automatically and review]
  X --> M[Record denial when available and flag failures]
```

Production exception disabled. An explicit refusal or revocation blocks simulation under the proposed policy. No weak match or sensitive QR payload. Stop reads immediately on policy failure or timeout regardless of notification delivery. Retry safe notices independently. Review anomalies and all exception uses.

### Implemented development drill
The training wristband is public fictional input. It cannot establish identity. The doctor chooses a scenario, never a patient. The normal-consent branch exits without a grant. Only arrival and private cases can issue a one-read session. A private case suppresses the contact preview. No contact details, QR payload, chart data or outbound delivery are used. Production requests fail the existing environment guard.

The server checks active organization, role, current reviewed passkey, login family, policy, scenario and expiry at disclosure. The unique read and outcome audit commit before a response. On database failure no summary is returned. An outage can prevent audit persistence. Use the independent hospital fallback in every denial or outage. Only a different reviewed administrator in the same organization can accept or escalate a closed attempt. Escalation is a local record only.

## Request-local search
The authenticated patient profile determines scope. Staff, consent, drill and family grants cannot add search candidates. Only the latest version of a nondeleted owned record with ready state and a matching pipeline is eligible. Apply category and date constraints before decrypting. Search uses the latest correction per page. The profile lock serializes owner edits and shared record locks protect selected records. Recheck the session using a fresh clock and compare eligible version IDs and correction counts before response. A changed scope or failed audit withholds excerpts.

The API accepts a POST body. Request logs store no search content. Outcome audits use the existing operation and status fields. No query, plaintext index or vector cache is persisted. Each search is limited to 30 attempts per owner per minute alongside the shared write bucket. Already displayed excerpts cannot be recalled.

## Local document processing
Use only synthetic inputs. Both reads and corrections require current owner authorization and a ready, undeleted version. The extraction route checks eligibility before decryption and again before publishing. A changed checksum or lost session prevents publication. Processing runs outside the database transaction. Application code uses fixed executable paths and arguments and streams local data through pipes. The OCR model digest is checked before recognition. Treat all derived text as untrusted display content. Never use it to grant access, issue commands or direct care. No third-party document transfer, public retrieval or background model authority. The worker runs as the local account and is not a hardened isolation boundary.

## Retention and review gates
- Use disposable synthetic fixtures. Expire temporary uploads and remove test data after approved test cleanup. Revocation immediately blocks further access. For deletion requests verify identity, restrict use, evaluate holds, purge eligible files, chunks, vectors and caches, keep minimal evidence and reapply deletions after restore. Past downloads cannot be recalled.
- Before live processing, Indian privacy counsel must confirm applicable [DPDP rules](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf), Act commencement, lawful purposes, notices, withdrawal, children and guardians, rights, vendors, transfers, retention periods by class and breach response. Assess Aadhaar restrictions separately before any change.
- Security lead and counsel must assess [CERT-In directions](https://www.cert-in.org.in/Directions70B.jsp), reporting timelines, log handling and incident ownership. Rehearse containment, session revocation, evidence preservation, required notification and recovery.
- Require legal and clinical sign-off on matching, emergency eligibility, duration, minimum fields, fallback and review. Before any clinical AI use assess intended purpose, CDSCO applicability and independent clinical evaluation. No diagnosis, prescriptions, dosage changes or verified scan interpretation.
- Before [ABDM participation](https://abdm.gov.in/strapicms/uploads/HIP_HIU_Guidelines_f85df336ec.pdf) verify current official conditions, sandbox permissions and separate production authorization. In-app donation preference has no official registration effect.
- Require independent security testing, key rotation, tested encrypted backup restoration, operational readiness and founder release approval before real data. No external AI processing without an approved lawful arrangement.

## Phase 06 local vault
The backend verifies the session before multipart parsing and again inside the write transaction. Early denials use the same insert-only outcome log. The scanner reads verified bytes over stdin. ClamAV must return a clean verdict with scanned files and pass the three-day freshness check. A separate timed Python process checks format structure. Only ready versions can be downloaded. Retrieval rechecks ownership, deletion, DPAPI decryption and SHA-256, and requires a successful audit insert.
DPAPI protects file payloads under the Windows account. Metadata and hashes remain readable to the application role. Local parsers and scanner temporary files are outside a hardened sandbox. No guarantees against malicious content or a compromised account. Restrict use to synthetic fixtures.

## Phase 07 synthetic staff access
A patient session alone permits application, invitation acceptance, the patient's own confirmation decisions and enrollment setup. The local operator reviews an active member and current key via review_staff.py. Decisions are append-only per pair. The operator uses the runtime DB identity and has no separate platform role. Keep local credentials and command access restricted. The Chrome fixture simulates the operator via stdin on medivault_test only.
A single-use 90-second challenge checks the active session family, member and ceremony. The relying party is localhost. WebAuthn checks the configured origin and requires user verification. Six starts and six proofs per user per minute. Successful assertion sets a separate Secure HttpOnly SameSite Strict host cookie for five minutes. Each staff operation checks live family, role, status, current generation, approval, founding admin verification and organization. Logout revokes the family. Password recovery invalidates old factors by generation and requires a new review before privileged use.
Only doctors and receptionists can start up to five lookups per member per minute. Missing and existing UUIDs both return pending. Matching is not consent. Only the Phase 08 consent policy can authorize a doctor to use a patient's vault. Review the synthetic matching policy before any real identity workflow.

## Phase 08 synthetic consent
The API derives the patient and category from a confirmed draft. Grant use requires the named doctor's active membership in the same verified organization, current reviewed factor, live login and staff session, matching purpose and action, active approval and unexpired deadline. A doctor receives no patient document catalog. Each download checks the selected version, category, owner, readiness, deletion and integrity. Each upload checks access before parsing and again in the write transaction. It stores the clinician as uploader and uses the same bounded quarantine as the patient vault.
Consent row locks serialize use with withdrawal. Withdrawal stops subsequent checks. It cannot retrieve files already delivered or undo a previously accepted upload. Patient and staff operations use the existing redacted outcome log. Patient history includes requests, decisions, revocations, successful downloads, submissions and applicable scope denials. Foreign lookups do not disclose a grant to the caller. Failed audit writes roll back the transaction. The separate withdrawal rate bucket remains limited. All data is synthetic.

## Phase 09 family access
The sender can share only their own undeleted ready versions. The named recipient must have a verified local account, sign in and confirm the current password with Argon2id. A pending invitation shows the sender and deadline without document metadata. Rate limits are ten invitation attempts per sender per minute and five verification attempts per recipient per minute alongside the normal IP limits. This is password confirmation, not staff MFA. Emergency contacts and staff roles have no implied family authority.
The backend checks recipient identity, credential generation, active status, deadline, version membership, patient ownership, deletion, scan verdict and stored content integrity for each download. Withdrawal and reads lock the relationship. Audit failure withholds the result. Only the patient sees the outgoing event list. Availability and expiry reminders require sender permission, unmuted recipient settings and accessible content. No outbound notifications or live data.
