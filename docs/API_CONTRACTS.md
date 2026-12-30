# REST contracts
## Phase 17 | Private requests and operator controls
Under /api/v1 all routes require a session and send no-store. POST requires Origin and CSRF. Patient writes also require profile If-Match.
- GET /patients/me/requests returns patient_id and private items. POST takes only kind (support, export, erasure, security), returns 201 with id and rejects duplicate active categories. POST /patients/me/requests/{ticket}/withdraw withdraws the owner's open or reviewing request.
- GET /admin/events requires the configured membership and factor, active reviewed Admin and unexpired staff unlock. Returns staff expiry, 24-hour aggregate outcomes, up to 50 pending membership references and up to 50 active cases excluding the operator's account. No record or contact fields. POST /admin/export returns hours and three counts only.
- POST /admin/cases/{ticket} takes revision and status. Start reviewing, then close support, refer privacy cases or contain a requested security sign-out. Containment revokes current login sessions. Only contained security cases can then close. No web endpoint grants operator status or approves staff keys. Denied access 401/403, missing or self case 404, stale transition 409, invalid payload 422, database audit outage 503.

## Phase 16 | Development mock billing
GET and POST /api/v1/subscriptions/me use the authenticated patient. GET and POST /api/v1/subscriptions/organizations/{hospital} require an active verified Admin and current passkey session. GET returns mock, account, current, status, revision, offer, basic_limit, ends (epoch seconds), allowed actions and invoices. No payment metadata is accepted.
- POST requires origin, CSRF, Idempotency-Key UUID, plus profile If-Match for /me. Body fields are action (trial, checkout, cancel or refund), revision, amount (integer test INR) and days. Trial requires zero amount and configured trial days. Checkout requires configured price and term. Cancel uses zeros. Refund uses the original amount and zero days.
- Response 200 contains the event UUID. Same actor and key with the same scoped body returns the prior UUID after authorization. Changed scope, price, duration, stale revision, duplicate signed delivery or invalid transition yields 409. Malformed input 422, access or signature rejection 401/403, stale profile 412 and failed audit 503. No public callback.
- Insurance overview now includes claim_limit. Claim creation enforces the current patient plan against the count of unique eligible versions.

## Phase 15 | Private organizer
All paths below use /api/v1, a verified owner session and no-store. Writes require allowed Origin, CSRF and profile If-Match. Patient identity comes from the session. Requests use JSON.
- GET /insurance/policies returns patient_id, policies, claims, eligible document metadata, donation choice and mock notices. A hidden claim version appears as null. GET /notifications returns mock, as_of and items with policy UUID, days and generic preview.
- POST /insurance/policies with insurer, reference, expires (YYYY-MM-DD) and reminders (boolean). PATCH /insurance/policies/{policy} with expires, reminders and revision.
- POST /insurance/policies/{policy}/claims with reference and documents (1-10 distinct eligible version UUIDs). PATCH /insurance/claims/{claim} with stage (preparing, review or closed) and revision.
- PATCH /donation-preference with revision (initially 0) and preference (unset, interested or decline). References use DEMO- plus 1-27 uppercase letters, digits or hyphens. Creates return 201 and id. Updates return 200. Invalid input 422, missing link 404, stale update or duplicate 409, stale profile 412 and audit outage 503.

## Document assistant
Under /api/v1/records/{rid}/versions/{vid}, POST /ask with question (1-160 characters) and revisions (ordered page revisions). Owner session, CSRF, origin and profile If-Match required. Latest ready extracted version only. Six requests per patient per minute. Returns receipt, status (answered, conflict, abstained), conflicts and facts with field, value, quote, page, revision and method. POST /answers/{receipt}/feedback with boolean helpful once. Missing scope or receipt 404, stale evidence or duplicate 409, unavailable worker or failed audit 503.


## Phase 12 local search
POST /api/v1/records/search uses the patient session, trusted Origin, X-MediVault-CSRF and quoted profile If-Match. JSON contains query (2-100 characters, 1-8 tokens of at most 64 characters, at least two alphanumeric characters overall), optional mode (hybrid default, keyword or vector), optional Vault category and inclusive after/before ISO dates. Caller-supplied patient and version fields are rejected.

200 returns documents (eligible version count), pipeline, ranker and up to ten items. Each contains record_id, version_id, number, title, category, occurred_on, page, revision, method, ordinal, start, end, excerpt and match type. Page numbering starts at one. Ordinal and Unicode text offsets start at zero, end exclusive. Empty matches return an empty list. Errors include 401 expired or missing session, 403 policy denial, 409 changed scope, 412 profile mismatch, 413 search budget exceeded, 422 invalid input, 429 throttled and 503 dependency failure.


## Phase 11 under /api/v1/records/{rid}/versions/{vid}
Both POST routes require owner cookies, trusted origin, CSRF header and If-Match for the profile version.
- /extract returns 200 with version, pipeline and ordered pages. Each page includes original extraction, current text, method, mixed-content hint, original mean OCR word score or null, field suggestions and correction revision. Cached reads do not rerun OCR.
- /corrections accepts page (one-based), revision and text. Returns the updated result. Corrected text is reclassified. Original text and confidence are retained. A stale revision returns 409.
- Anonymous 401, wrong owner or missing/deleted source 404, unavailable version 409, stale profile 412, validation 422, throttled 429, reader or storage failure 503. Six uncached attempts per patient per minute. No sharing grant authorizes these routes.


## Phase 10 local simulation under /api/v1/emergency
All operations require a staff session with a reviewed passkey. Writes use the existing Origin and CSRF checks. Production is disabled. No API accepts a patient locator.

|Route|Behavior|
|---|---|
|POST /requests|Doctor submits hospital UUID, attempt UUID, scenario, reason and fictional proof. 201 includes decision, request ID, nullable expiry and mock notice flag. Normal consent has no expiry or read rights.|
|POST /requests/{rid}/read|Same doctor's membership and login family submit hospital UUID. Returns the fixed training summary once before expiry.|
|GET /history/{hospital}|Admin sees up to 50 local attempts, pending reviews first, including decision, read time and outcome.|
|POST /requests/{rid}/reviews|Independent Admin submits hospital UUID and accepted or escalated outcome for a closed request. 201 once.|

Unauthenticated 401, denied or expired 403, duplicate submission or review 409, invalid fields 422, throttled 429 and unavailable 503. A denied attempt never supplies a summary.

## Local authentication
Use /api/v1/auth with JSON, credentials included, and the configured frontend origin (default http://localhost:3000). Every POST requires that exact Origin and the custom header X-MediVault-CSRF set to 1. An unapproved origin cannot complete a credentialed browser preflight. Use the same hostname for frontend and backend. Never expose session cookies to frontend JavaScript.

1. POST /register with login and password. Synthetic email handles end in .invalid. Password length is 15–128 characters. POST /password-reset with login only. Both return 202 with challenge_id and delivery set to development_mock, including for ineligible accounts.
2. Supply challenge_id and a six-digit code string to POST /otp/verify. This creates the user. For recovery use POST /password-reset/confirm with the additional new_password field. No automatic login follows either operation.
3. POST /login with login and password. A successful response sets two HttpOnly cookies. GET /session returns only the authenticated user UUID. POST /refresh once per rotation. Serialize refresh attempts across tabs because replay revokes the family. POST /logout clears both cookies and revokes that family.
4. Expect 401 for failed proof or credentials, 403 for origin or header violations, 422 for invalid bodies, 429 for throttling and 503 for unavailable dependencies. No public OTP retrieval endpoint exists.

## Patient workspace
Use the authenticated cookie, exact Origin and X-MediVault-CSRF header for patient writes. Send If-Match with the current profile version in double quotes. Each successful mutation returns a fresh version. Reload on 412. A missing or foreign contact returns 404. Duplicate active email or a sixth contact returns 409. Responses use no-store. The backend selects the owner without accepting a patient ID in the payload.

## Endpoint inventory
Paths below are relative to /api/v1. Phase 01 additionally serves GET / with application, version and running status. Phase 02 adds database readiness. Phase 03 implements local synthetic authentication. Phase 05 implements authenticated patient self-service. Later phases remain proposals. Validate inputs and outputs with Pydantic and publish OpenAPI in development. Use JSON, opaque UUIDs and UTC timestamps. Reject undeclared sensitive fields. Session identity and verified membership determine scope server-side.

|Phase|Method and path|Inputs and success|
|---|---|---|
|01|GET /health|200 with status, service, version and environment|
|02|GET /ready|200 with status and dependencies.database both ready, or 503 with both unavailable. No database error details. No caching.|
|03|GET /auth/session|200 with user_id for an active session or 401|
|03|POST /auth/register, /auth/otp/verify, /auth/login|Login handle, secret or challenge proof as applicable. Generic 202 for initiation, 200 for successful verification or session|
|03|POST /auth/refresh, /auth/logout, /auth/password-reset, /auth/password-reset/confirm|Rotate session 200, revoke 204, generic reset 202, consume proof 204|
|05|GET or PATCH /patients/me|200 with patient_id, display_name, birth_date, city, mask_id, date_style, version and active contacts. PATCH accepts only the five editable profile and preference fields.|
|05|POST /patients/me/contacts|Supply name, relationship and synthetic email. Returns 201 with updated profile.|
|05|PATCH or DELETE /patients/me/contacts/{contact_id}|Replace contact details or archive an owned contact. Returns 200 with updated profile.|
|05|GET /patients/me/timeline|200 with patient_id and up to 50 items ordered by descending date. No write route.|
|06|POST /records, GET /records, GET /records/{id}|Multipart file and category return 202 with job ID. Scoped lists and details return 200|
|06|GET /records/{id}/versions/{versionId}/content, DELETE /records/{id}|Recheck parent and version. Private stream 200 or deletion request 202|
|07|POST /hospitals, /hospitals/{id}/invitations, /hospitals/{id}/lookup|Organization 201, staff invite 202 or minimal candidate challenge 200. No identifier in URL|
|08|POST /consents, POST /consents/{id}/decision, POST /consents/{id}/revoke|Request 201, patient decision 200 or immediate revocation 204|
|08|GET /patients/me/access-history|Patient-filtered audit page 200|
|09|POST /caregivers/invitations, POST /caregivers/{id}/accept|Scoped invitation 202, verified acceptance 200|
|10|POST /emergency/requests, POST /emergency/requests/{id}/reviews|Simulation reason and match proof, restricted session 201 if allowed. Review 201|
|13|POST /ai/queries|Question and patient context, 200 with labeled answer or abstention and version/page citations|
|15–17|GET /insurance/policies, GET /notifications, GET /subscriptions/me, GET /admin/events|Individually authorized views 200, operational data only for admin|

## Original consent example (superseded by the local Phase 08 contract below)
Synthetic request after verified matching. Resolve requesting actor from session.

```json
{
  "patient_id": "00000000-0000-4000-8000-000000000001",
  "purpose": "encounter_review",
  "actions": ["read"],
  "version_ids": ["00000000-0000-4000-8000-000000000002"],
  "expires_at": "2027-02-01T10:00:00Z"
}
```

A successful request returns a request ID and pending state. Only the patient can narrow and approve or reject it. Reject expired requests, added scopes and conflicting transitions. Recheck authorization even on retries.

## Shared behavior
- Return X-Request-ID on every response. Generate safe correlation IDs. Omit secrets, uploaded text, prompts and identifying details from errors and logs.
- Lists return items and next_cursor. Default limit 20, maximum 100 proposed. Allowlist filters such as category and date. Use stable descending event time and ID order, bind cursor to authorized scope and recheck each page.
- Require Idempotency-Key for retryable uploads, grants and billing writes. Bind to actor, tenant, route and request digest. Same key with changed payload yields 409. Never replay private data after access ends.
- Use 401 for missing authentication, 403 for policy denial, 404 to conceal inaccessible objects, 409 for state conflicts, 413 for size, 415 for format, 422 for validation, 429 for throttling and 503 for unavailable dependencies.

```json
{"error":{"code":"resource_unavailable","message":"Record unavailable.","request_id":"demo-001"}}
```

## Local vault under /api/v1/records
All routes require a patient session. Writes require the configured Origin, X-MediVault-CSRF set to 1 and the quoted profile version in If-Match. POST multipart fields are file, title, category, occurred_on and optional record_id for a new version with matching metadata. Supply a UUID Idempotency-Key. A 202 response contains id, job_id (version UUID) and state. Reusing a key with different input or duplicating non-rejected content within the active vault returns 409.
GET the collection, /{id} for version states or /activity for recent events. POST /{id}/versions/{version}/retry schedules pending or blocked work. GET /{id}/versions/{version}/content returns an attachment only for a ready version. DELETE /{id} requests deletion (202). Missing, foreign or hidden resources return 404. Oversized, unsupported and malformed uploads return 413, 415 and 422 respectively.

## Local organization API under /api/v1/hospitals
Authenticated GET returns the caller's memberships and patient requests. POST name and kind to submit an application. For an organization UUID use POST /{hospital}/passkey then POST /{hospital}/verify with challenge id and browser credential JSON. Enrollment requires subsequent manual approval. An assertion creates a short-lived staff cookie. All writes require the normal Origin and CSRF checks.
Admin operations are GET /{hospital}/team and POST to /{hospital}/invitations or /{hospital}/deactivate/{member}. The invited account posts to /{hospital}/accept. Doctors and receptionists post patient_id to /{hospital}/lookup then GET /{hospital}/matches. Only the patient can POST confirm to /matches/{match_id}/decision. Only the requesting doctor can POST match_id and category to /{hospital}/drafts. No body accepts file bytes or grants. Protected responses use no-store.

## Phase 08 local API under /api/v1
GET /consents returns the current patient's requests and eligible ready versions. POST /consents accepts hospital, match_id, action (read or upload), purpose (encounter_review or follow_up) and minutes (1 through 1440). The patient and category come from a confirmed match and draft. Pending retries with identical input return the existing ID. POST /consents/{cid}/decision accepts approve, optional shorter minutes and a version_id required only for approved reads. POST /consents/{cid}/revoke returns 204. Use UUID Idempotency-Key for proposals, decisions and uploads. Require the same origin and CSRF protections as other writes.
GET /consents/doctor/{hospital} lists the unlocked doctor's own requests. GET /consents/doctor/{hospital}/{cid}/versions/{vid}?purpose=encounter_review returns a private attachment. POST /consents/doctor/{hospital}/{cid}/upload?purpose=encounter_review accepts multipart file, title, occurred_on and matching category. Use follow_up instead for that purpose. No record_id or replacement is allowed. A 202 response indicates submission for scanning. GET /patients/me/access-history returns up to twenty events and next_cursor. Supply that UUID as before for older events.

## Phase 09 local API under /api/v1/caregivers
All routes require a current account session and use no-store. Writes require the configured Origin and X-MediVault-CSRF header. GET the collection for relationships, the caller's own eligible versions and the latest 50 outgoing activity entries. POST /invitations requires UUID Idempotency-Key, login, version_ids, minutes and optional alerts (false by default). Submission returns 202. Only an eligible registered address creates an invitation. Duplicate live recipient, maximum capacity and stale request conflicts return 409.
POST /{gid}/accept requires the recipient's current password in the body. POST /{gid}/decline is recipient-only. POST /{gid}/revoke is owner-only and returns 204. PATCH /{gid}/settings accepts muted only for a live recipient with patient-approved alerts. GET /{gid}/versions/{vid} returns a private attachment for an active scoped recipient. No family write or delegation API exists.
