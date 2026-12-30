# Logical PostgreSQL model
## 0014 | Request history and aggregate monitoring
service_cases links patient, category, UUID and creation time. case_steps appends a unique revision per case with status and operator membership, or a null operator for owner withdrawal. operator_actions records request UUID, membership, time, action and optional case ID. The application can insert but cannot read this audit table. The recent_outcomes security barrier view groups the previous 24 hours of auth_events by outcome class. It grants no direct access to raw event rows. No automated purge or document mutation.

## 0013 | Synthetic subscriptions
subscription_plans holds server-side test settings. Basic is free. Plus, Clinic and Hospital use sample INR 149, 5000 and 25000 for 30 days with a one-time seven-day trial. No public pricing approval is implied. An authorized database maintainer can configure price_inr, trial_days (0 disables), term_days and claim_limit within the table checks. Runtime roles only read plan rows. Changes affect new offers and current checklist limits. Basic and Plus start at 10 and 20 documents, organization plans have no personal limit.

payment_events is an insert-only ledger for the app. Each event belongs to exactly one patient or hospital. Unique actor/request key, account revision and event UUID protect retries. A checkout event doubles as a mock invoice with amount and term snapshots. Cancellation and refund reference that checkout. Current status is derived from the latest revision and server time. No background scheduler or separate mutable subscription row.

## 0012 | Private organizer
insurance_policies belongs to a patient and has a unique per-owner reference. insurance_claims belongs to a policy with a unique reference per policy. insurance_claim_documents pins a claim to version UUIDs with a composite primary key. The API checks patient scope on link creation and every view. organ_donation_preferences stores an append-only sequence per patient. The current choice is the highest revision. Runtime grants permit limited updates to expiry, reminder settings, stage and revisions. No delete grant or delivery queue.

## 0011 | Owner feedback
answer_receipts references patient and version with UUID, status and creation time. answer_feedback uses receipt as primary and foreign key with a helpful boolean and timestamp. Application grants allow select and limited insert. No question, quote or model output. Removal requires separate approval.

## Revision 0010 - extraction and correction history
extractions stores one DPAPI-protected page list per record version and pipeline. page_corrections keys encrypted edits by version, pipeline, page and sequential revision. Both tables allow application reads and inserts only. Original bytes remain in record_versions. No new patient locator or public access. The profile lock serializes publication and edits. A deletion request hides all derivatives with the original pending retention review.

## Revision 0009 - fictional drills
drills records the staff membership, login family, unique per-member attempt, scenario, match result, reason, policy, decision, mock notice and creation time. The same row represents a single restricted session only when allowed, with a mandatory 120-second deadline. There is no patient foreign key. drill_reads and drill_reviews each use the request ID as a primary key, enforcing one disclosure and one review. Reviews record the administrator membership, decision and database time. Runtime roles can select and insert, with no update or delete grants.

## Implemented schema · revision 0001
The medivault schema contains two tables. UUIDv4 values are generated in the application. Each patient belongs to one user. A user can have at most one patient. The login must be nonempty, lowercase and trimmed. The unique foreign key prevents duplicate patient links and orphan inserts fail.

```mermaid
erDiagram
  users ||--o| patients : represents
  users {
    uuid id PK
    varchar login UK
  }
  patients {
    uuid id PK
    uuid user_id FK,UK
  }
```

## Implemented authentication · revisions 0002 and 0003
```mermaid
erDiagram
  users ||--o| credentials : authenticates
  credentials ||--o{ user_sessions : owns
  user_sessions ||--o{ session_tokens : rotates
```
A user may have one credential row holding its password hash and reset generation. Session rows represent families. Token rows retain spent digests for replay detection. Challenges are independent because registration precedes user creation. The auth_limits table stores hashed rate buckets. The insert-only auth_events table contains no credentials or login handles.

## Patient workspace · revision 0004
```mermaid
erDiagram
  users ||--o| patients : represents
  patients ||--o| patient_profiles : describes
  patients ||--o{ emergency_contacts : lists
  patients ||--o{ timeline_entries : owns
```
The migration preserves patient UUIDs and creates missing patient links for credentialed accounts. Registration creates the linked patient and profile in its verification transaction. Profiles hold optional display name, date of birth and city, display preferences and a random write version. A partial unique index prevents duplicate active contact email addresses for one patient. Timeline rows are read-only to the runtime.

## Proposed expansion
The broader target model below includes future entities and relationships. The implemented sections above describe current storage.

```mermaid
erDiagram
  users ||--o{ user_sessions : owns
  users ||--o| patients : represents
  users ||--o{ user_roles : holds
  roles ||--o{ user_roles : assigns
  roles ||--o{ role_permissions : includes
  permissions ||--o{ role_permissions : maps
  patients ||--o{ patient_identifiers : has
  patients ||--o| patient_profiles : describes
  users ||--o{ hospital_memberships : joins
  hospitals ||--o{ hospital_memberships : contains
  hospital_memberships ||--o| hospital_staff : details
  hospital_memberships o|--o{ user_roles : scopes
  patients ||--o{ medical_records : owns
  hospitals o|--o{ medical_records : originates
  medical_records ||--|{ medical_record_versions : preserves
  medical_record_versions ||--o| document_metadata : describes
  patients ||--o{ consents : controls
  users ||--o{ consents : receives
  hospital_memberships o|--o{ consents : restricts
  consents ||--o{ consent_scopes : bounds
  medical_record_versions o|--o{ consent_scopes : targets
  patients ||--o{ caregiver_relationships : invites
  users o|--o{ caregiver_relationships : accepts
  patients ||--o{ emergency_contacts : names
  patients ||--o{ emergency_access_requests : concerns
  hospital_staff ||--o{ emergency_access_requests : requests
  emergency_access_requests ||--o| emergency_access_sessions : authorizes
  emergency_access_requests ||--o{ emergency_access_reviews : receives
  users o|--o{ audit_events : acts
```

```mermaid
erDiagram
  medical_record_versions ||--o{ document_processing_jobs : queues
  medical_record_versions ||--o{ document_chunks : yields
  document_chunks ||--o{ document_embeddings : encodes
  users ||--o{ ai_queries : asks
  patients ||--o{ ai_queries : concerns
  ai_queries ||--o{ ai_citations : supports
  document_chunks ||--o{ ai_citations : references
  ai_queries ||--o{ ai_feedback : receives
  patients ||--o{ insurance_policies : holds
  insurance_policies ||--o{ insurance_claim_documents : groups
  medical_record_versions ||--o{ insurance_claim_documents : links
  patients ||--o{ organ_donation_preferences : revises
  users ||--o{ notifications : receives
  subscription_plans ||--o{ subscriptions : defines
  users o|--o{ subscriptions : individual
  hospitals o|--o{ subscriptions : organization
  subscriptions ||--o{ payment_events : records
```

## Proposed keys and invariants
All entities use UUID primary keys, explicit foreign keys and UTC timestamps. Use unique pairs for join tables. Index foreign keys and frequent filters. Reject orphaned records. Restrict deletion of referenced versions until retention review.

|Area|Columns and constraints beyond primary keys|
|---|---|
|Identity|Unique normalized login, password hash, session family, refresh digest, expires_at and revoked_at. Unique patients.user_id and identifier (scheme, value). One profile per patient.|
|Organization|Unique (hospital_id, user_id) membership with status. Match scoped role and consent recipients to the same user and membership by composite FK. Unique role and permission codes.|
|Vault|Index (patient_id, occurred_at, id). Optional origin hospital confers no read rights. Unique (record_id, version_no) and opaque object key. Store checksum, uploader, MIME, size and quarantine state. Deduplicate only within patient scope.|
|Consent|Patient, recipient, membership where required, purpose, state, start, expiry and revocation. Index recipient, patient and state. Bind scope to action and patient-owned version for reads or explicit contribution for uploads. Reject mismatched patients.|
|Family and emergency|Serialize invitation count per patient. Contact is separate from grant. Request stores actor, confidence outcome, reason and policy version. Unique session per request with mandatory end time. Review stores reviewer, outcome and time.|
|Processing|Unique job per version, operation and pipeline revision. Chunks keyed by version and ordinal retain page span. Unique embedding per chunk and model revision. Citations bind queries to authorized chunks.|
|Operations|Audit actor, tenant, opaque target, action, outcome, policy revision, correlation ID and time. Index tenant/time and patient/time. Exactly one subscriber type. Unique provider and external event ID. Version preferences and minimize notification payloads.|

Use reviewed Alembic changes with additive rollout, synthetic upgrade and downgrade tests and verified backup before risky changes. Rehearse restore for irreversible transformations. Require approval before destructive changes. See [retention gates](SECURITY.md).

## Local revision 0005
records holds owner, document metadata and deletion timestamp. record_versions holds numbered encrypted payloads, uploader, digest, patient-scoped request key, fingerprint and scan state. record_events holds append-only actions. Runtime updates are limited to deletion timestamp and scan state. The timeline includes undeleted records with a ready version.

## Local revision 0006
hospitals and staff hold applicants and unique organization/user memberships. staff_keys stores a public key and counter by user and credential generation. staff_reviews binds decisions to a member and key. staff_challenges and staff_sessions reference the existing session family. staff_matches references a requester in the same hospital and optionally a patient. encounter_drafts contains one category per confirmed request. Only status, signature counter, challenge use and match decision columns receive UPDATE. No new DELETE privileges.

## Local revision 0007
consents references the encounter draft and current reviewed key. The draft and match identify the member, organization, patient and category. One row per match and action stores the request digest, decision, deadline, selected version or contributed version and withdrawal time. Effective expiry is evaluated at use time. The policy verifies version ancestry through the patient. consent_events references the request, with database-generated event IDs and timestamps. Runtime can append and read events. No runtime DELETE on either table.

## Local revision 0008
caregivers holds patient, recipient, generation, expiry, status, numbered slot, patient alert permission, mute preference and request fingerprint. Transaction-scoped advisory locks protect slot allocation. Partial unique indexes cover live (patient,slot) and (patient,recipient) pairs. Expiry is enforced at use and expired rows are retired on the next eligible invitation. caregiver_versions binds a relationship to exact version IDs. caregiver_events stores append-only activity. Runtime updates are limited to relationship status and mute preference. No new delete rights.
