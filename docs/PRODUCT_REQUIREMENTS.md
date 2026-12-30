# Product requirements and acceptance
## Proposed MVP through Phase 08
Demonstrate a synthetic patient uploading a lab report, sharing one version with a verified clinic doctor and withdrawing access. Measure success by the complete journey, including denial after revocation. Keep the portal useful without AI.

|Actor|Allowed behavior and acceptance test|
|---|---|
|Patient|Register, verify phone control, sign in, manage profile, contacts and settings, see unique ID, timeline, private files and access history. A second account cannot read or alter them.|
|Hospital admin|Register organization, await manual verification, invite and deactivate staff. An admin role alone cannot read records.|
|Receptionist|Locate a candidate through an approved minimal lookup. Ambiguous identity stops the workflow.|
|Doctor|After confirmation, request a purpose, action, record scope and expiry. Read or contribute only within that grant. Upload requires explicit write permission.|
|Nurse|Limit access to approved assigned duties and scope. Deny unrelated history.|
|Caregiver, after MVP|Accept one of two invitations. Show only granted information until expiry or revocation. No delegation.|
|Platform admin|Review verification and operational events with privileged controls. No default clinical access.|

```mermaid
flowchart LR
  A[Register and sign in] --> B[Upload synthetic report]
  B --> C{Validation and scan pass?}
  C -->|No| D[Quarantine and show status]
  C -->|Yes| E[View timeline and record]
  E --> F[Review request and history]
  F --> G[Revoke and check denial]
```

```mermaid
sequenceDiagram
  participant D as Verified clinician
  participant S as API
  participant P as Patient
  D->>S: Confirm match and request access
  S->>P: Show requester, purpose, scope and expiry
  alt Patient declines or request expires
    S-->>D: Deny without clinical data
  else Patient grants scope
    P->>S: Confirm selected scope
    D->>S: Request version
    S->>S: Recheck role, tenant, grant and version
    S-->>D: Return only authorized content
    P->>S: Revoke
    D->>S: Retry download
    S-->>D: Deny and audit
  end
```

## Surface and quality requirements
Public pages cover product, workflow, hospitals, about, contact, approved pricing, draft privacy and terms, registration and login. Patient pages cover dashboard, profile, uploads, timeline, details, consent, history, contacts and settings. Hospital pages cover onboarding, organization, staff, matching, requests, authorized encounters and settings. Deliver each screen when its API works.

Use navy, teal, neutral gray and white. Verify contrast, keyboard focus, form feedback, responsive layouts, loading, empty and error states, confirmation for sensitive actions and accessible notifications. Label synthetic data. Avoid false statistics or inactive controls. Dark mode is optional.

## Later outcomes
Family sees scoped records, permission status, settings and approved alerts. Emergency QR carries only an opaque locator. Hospitals can review simulated exceptions. Patients and eligible clinicians can inspect AI citations against original pages. Add insurance, donation preferences, notices, subscriptions and admin monitoring as scheduled in [roadmap](ROADMAP.md). Defer DICOM, live integration and real emergency access to separate approvals.
