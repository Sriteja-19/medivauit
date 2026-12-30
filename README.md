# MediVault AI
For the synthetic Phase 19 checks, see the [local release and recovery guide](docs/RELEASE.md). Live use remains blocked.

## Support, privacy and platform operations
Local databases are at revision 0014. Do not repeat the migration. Open Settings to queue a fictional request, review its status or withdraw an open request. Export and erasure cases record requests for manual review only. Choosing Sign out all sessions requires a separate operator action. There is no emergency response service.

The operations dashboard is off by default. See [local operations guide](docs/OPERATIONS.md) for trusted configuration, verification, export and recovery steps. A hospital administrator alone cannot open the dashboard.

## Mock subscriptions and invoices
Both local databases have migration 0013. Do not repeat it. Open Settings and scroll to My plan. Review a free trial or mock checkout and confirm. Expand Mock invoice for the reference, test amount and original term. Cancellation returns to Basic immediately. For a paid term, simulate a full refund before the original deadline or wait until it expires to check out again. Refresh billing after changes elsewhere. No payment details, live charges, renewal, transfers or official invoices.

Use Teams after a verified admin passkey to try a separate organization plan. The simulation never grants access to patient information. Basic permits ten documents per new claim checklist, Plus permits twenty. Existing checklists and record downloads remain accessible. See docs/DATABASE_SCHEMA.md for local test settings.

## Insurance and private preferences
Local databases have revision 0012. Do not repeat the upgrade. In Insurance, add a fictional insurer, a DEMO- reference such as DEMO-100 and an expiry date. Enable previews and choose the displayed India date to see a same-day reminder. Refresh after midnight or edits elsewhere. Disable previews under Manage expiry and reminders.

For a claim, upload fictional documents to Vault first. Open New claim checklist and choose one to ten ready versions. Save a DEMO- reference and update the local stage. A replacement or deletion hides the prior link. Create another checklist to use different versions. No file is sent. Under Organ donation preference choose No preference to clear the current choice. Earlier revisions remain private. No filing, enrollment or official registration. See [ABDM research](docs/PHASE_15_ABDM.md).

## Ask about a saved document
Synthetic Windows pilot only. Both local databases upgraded to 0011. Do not repeat the upgrade. Keep the verified CPU runtime and model in the locations in docs/TECH_STACK.md. In Vault open your newest ready version and select Extract or review text. Check the transcription and save corrections. Try Summary, Show providers, List dates or Report ID with Ask locally. Use Source page to inspect supporting text. Disagreeing values appear together. Rate once with Helpful or Not helpful. No clinical advice or free-form summaries. If the worker is unavailable, keep using page review and search.

*Your health history, securely connected.*

Local development prototype for a patient-controlled health record service in India. Phase 01 includes a responsive landing page and live FastAPI health checks. All clinical features are previews. Use synthetic examples only. Phase 02 adds local PostgreSQL persistence and readiness. Phase 03 adds synthetic backend authentication. Phase 05 adds a private synthetic patient dashboard. Phase 06 adds owner-only synthetic uploads. No public record routes or AI processing exist.

## Windows setup
Use PowerShell from the repository root. This workspace already has portable tools in the ignored .tools directory. Scripts prefer those tools for this process. Do not copy environments or executables between projects.

On a fresh Windows x64 machine, install [Git for Windows](https://git-scm.com/download/win) with command-line access, [Node 24 LTS](https://nodejs.org/en/download) with npm and [Python 3.14](https://www.python.org/downloads/windows/) with pip and venv. Select the x64 installers, allow Python on PATH and open a new terminal. For the exact portable versions see [tool inventory](docs/TECH_STACK.md). No Docker, PostgreSQL or API keys needed.

Run setup once. It checks prerequisites, creates backend/.venv when missing and installs dependencies. Use a process-only policy for these reviewed scripts if local scripts are blocked.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

## Start locally
Run each command in its own terminal, then open [MediVault AI](http://localhost:3000). Stop each server with Ctrl+C. Skip startup when that server is already running.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-backend.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-frontend.ps1
```

See [API root](http://localhost:8000/), [health](http://localhost:8000/api/v1/health), [readiness](http://localhost:8000/api/v1/ready) and development [Swagger](http://localhost:8000/docs). Readiness requires PostgreSQL and access to the workspace and vault tables. Without them it returns 503. Health remains available. Swagger's default web assets require internet access.

## Local database
This workspace is configured. Keep PostgreSQL 18 on loopback port 5432. The application reads DB_PASSWORD from backend/.env for medivault_app in medivault_dev. Integration tests read TEST_DB_PASSWORD from backend/.env.test for medivault_test_app in medivault_test. Never put secrets in the frontend or root example.

For a new dedicated Windows instance only, run `.\backend\.venv\Scripts\python.exe scripts\check-local-db.py --provision` from the root. From backend, run `.\.venv\Scripts\python.exe setup_database.py` for migrations and the idempotent synthetic seed. Let setup create the private environment files. Enter passwords at the local prompts only. Existing files are preserved. The separately approved --fresh-round-trip option was used once for a newly created disposable database. Never repeat it on existing databases.

## Synthetic authentication
The existing local databases are migrated. On a new installation after database setup, run `.\.venv\Scripts\python.exe upgrade_local.py` from backend to apply forward migrations and initialize the private development mock key. Run the backend with the existing start script. Use only synthetic .invalid logins and unique test passwords.

For a development challenge run `.\.venv\Scripts\python.exe -m app.modules.mock_otp` from backend and enter the challenge UUID at the prompt. This local mock always uses the current environment. Never share the code or key. See [authentication contracts](docs/API_CONTRACTS.md) for the required Origin, custom header and cookie handling. Visit [registration](http://localhost:3000/register), [sign-in](http://localhost:3000/login) and [recovery](http://localhost:3000/forgot-password). Open both services using localhost. The [account page](http://localhost:3000/account) checks the session with FastAPI. The dashboard displays only the signed-in patient's synthetic data.

### Patient workspace
Sign in at localhost:3000/login and open /account. The Overview shows your masked patient ID. Try Profile, Contacts, Timeline and Settings using fictional details and .invalid email addresses. Contact removal archives an entry. No messages are sent. The timeline shows a document once a version passes scanning.

### Synthetic document vault
At /account choose Vault, then Upload document. Enter a title, category and date. Select a synthetic PDF, JPG or PNG up to 5 MiB. Check the version status before downloading. Add version preserves the earlier file. Request deletion hides every version immediately and retains the encrypted bytes for review. View activity shows the latest 50 events.

Use the same Windows account for storage and retrieval. The existing workspace uses .tools/av/clamav-1.5.5.win.x64/clamscan.exe and the main, daily and bytecode databases in .tools/clam-db. These files are outside Git. Missing or stale definitions can block release. Use Retry scan after restoring current trusted definitions or after an interrupted server process. No automated definition updates are configured by this app. Never disable the scan gate.

Both local databases have the vault tables from revision 0005. To update an older local installation with both databases configured, run `.\.venv\Scripts\python.exe upgrade_local.py` from backend and use the hidden administrator prompt. Do not run a downgrade.

### Synthetic organizations and staff
For a local database at 0007 run `.\.venv\Scripts\python.exe upgrade_local.py` from backend to apply 0008. This workspace is already upgraded. Keep using localhost and Chrome. Only use synthetic accounts. The passkey flow uses a compatible authenticator with user verification.

1. Open /account, select Teams and register a fictional clinic or hospital. Enroll a passkey. The application remains pending.
2. A trusted operator runs `.\.venv\Scripts\python.exe review_staff.py` from backend. Enter the membership UUID. Independently check the synthetic identity, organization, role and key reference before typing APPROVE or REJECT. There is no web approval route. Approval of the founding admin verifies the organization for the simulation.
3. Refresh Teams and unlock with the reviewed passkey. Staff privileges last five minutes. Invite an existing .invalid account. Invitations appear in Teams for 24 hours. The invited user accepts, enrolls if needed and completes the same operator review for that membership.
4. A doctor or receptionist can submit an exact synthetic patient ID. The patient opens Teams and chooses Confirm match or Decline. Refresh the requesting view within ten minutes. Only the requesting doctor can prepare a category-only draft. The admin can deactivate a member immediately.

### Patient-controlled sharing
Use separate browser profiles for the patient and doctor. All accounts and files must be synthetic.

1. In Vault, upload a sample lab report. Wait for Ready. In Teams, complete matching and prepare a Lab report draft as above.
2. In the doctor view choose Read one version or Upload one new document, the purpose and a duration of 1 to 1,440 minutes. Request permission while the match is valid. Each draft allows one request per action.
3. In the patient's Teams tab, choose Refresh requests. Check the requester, clinic, category, purpose and deadline. Reject or choose a shorter duration if desired. For reads choose exactly one ready version. For uploads allow one document. The actions require separate approvals.
4. In the doctor view choose Refresh requests. Download the shared version or submit the permitted file. Refresh the staff passkey after five minutes as needed. A submitted upload consumes its permission and enters normal vault scanning. Check the patient Vault for the result.
5. Revoke an active permission in Teams. Retry from the doctor's earlier screen and check the denial in patient Access history. Existing copies cannot be recalled. Use a new match for a new request.

### Family access
Use two separate browser profiles and registered synthetic .invalid accounts. No email or text is sent. The local development verification code is only for account setup and recovery.
1. In the patient profile, upload a synthetic document in Vault and wait for Ready. Open Family and choose Invite caregiver. Enter the exact test address, select 1 to 10 ready versions and choose 1 to 1,440 minutes from invitation. Optionally allow in-app availability and expiry alerts.
2. In the invited account open Family, then Shared with me. Decline or enter that account's password privately and accept. Check that only the selected versions are available. Alerts can be muted or restored when the patient allowed them.
3. Open Refresh family on the patient side, then Revoke family access. Retry the earlier download as the caregiver. The next request is denied. Refresh the patient view and open Family activity. Already downloaded files cannot be recalled.
4. Pending and active invitations together use up to two places. Decline, cancellation, expiry or revocation releases a place. Reinvite to share different versions. An emergency contact receives no access automatically. Recipient password reset invalidates existing invitations and access.

### Search your extracted pages
Use a fictional owner account. In Vault open a ready document and choose Extract or review text. Save corrections, then return to All documents. Only the newest version of each record can appear. It must be ready and have saved text. A newer version without text hides older matches.

1. Enter two or more characters under Search extracted text. Try `Cedar Clinic` on the sample below. Choose Search pages. Results show at most ten page excerpts. Review page opens the current transcription. Download still returns the original.
2. Under Filters and matching, choose the Vault category and inclusive document dates. These use saved Vault metadata, not OCR suggestions. Exact words requires all query tokens in a single excerpt, in any order. Character similarity also allows close spellings for words of five or more letters. Hybrid combines term frequency and spelling similarity. Numbers require exact tokens.
3. Change Cedar to Lake in the page text and save. Search for Cedar again and verify it is absent. Search Lake and reopen the corrected page. Clear search resets the form. Run a fresh search after changes in another browser.
4. This local prototype searches the signed-in owner's documents only. It cannot search shared charts, infer synonyms or answer clinical questions. No model download, database upgrade or additional service is required.

### Local English document review
Use the same Windows account that owns the private vault. See docs/TECH_STACK.md for Tesseract, model and license pins. Both local databases already have 0010. Do not rerun the migration here.

1. Upload a fictional English PDF, PNG or JPEG to Vault. When its version is Ready, choose Extract or review text. First use processes the selected version locally. Reopening uses the saved result.
2. Compare each page with Download. Try a heading such as Lab report and separate lines such as `Provider: Cedar Clinic`, `Date: 2026-01-25` and `Report ID: 12345`. The category rules recognize the six existing Vault categories. Missing or ambiguous suggestions need review. Original OCR word scores do not validate individual fields.
3. Edit Page text, choose Save correction and reopen. Compare Original extraction and download the original file again. The original file, Vault metadata and other versions stay unchanged. Save before changing pages. In a stale edit conflict, keep a private copy of any needed synthetic edit and reopen the review.
4. Scans with sideways text or complex layouts can fail. Check images embedded beside digital text manually. Reorient the synthetic source or enter corrected text as needed. If a worker is busy or unavailable, retry after checking the installation. No medical interpretation or automatic sharing.

### Emergency simulation
Use fictional cases only. Keep hospital procedures independent of the app. There is no live emergency endpoint, patient lookup, record access or message delivery in this drill.

1. Use two synthetic accounts in separate profiles. Follow the organization steps above to unlock a reviewed Doctor and a different Admin in the same organization.
2. As the doctor, open Teams and expand Emergency simulation. Select Arrival with an approved contact, Unresponsive arrival and enter the fictional band code `BAND-42`. Run drill. Check the mock Contact A notice and read the training summary once within two minutes.
3. As the administrator, open Teams, expand Emergency simulation and choose Refresh drill reviews. Accept or escalate the closed attempt. An unused grant becomes reviewable at expiry. Refresh to see changes.
4. Try an ambiguous match, refusal, revoked permission or outage. Expect no summary. Existing consent directs the operator to the normal workflow. No contact permission suppresses the mock notice. Six drill attempts per membership per minute are allowed.
5. Local schema revision 0009 is already applied here. For an older configured local database, run `.\.venv\Scripts\python.exe upgrade_local.py` from backend using the private administrator prompt. Never enter a password in chat.

### Chrome authentication checks
Run scripts/test.ps1 first to build the frontend. With ports 3000 and 8000 free, run `.\.tools\node-v24.24.0-win-x64\node.exe scripts/check-auth.cjs` from the root. This starts temporary local servers and Chrome, uses an isolated transaction on medivault_test and rolls it back. Never point other clients at this test fixture.

## Configuration
Health works without local files. For overrides copy backend/.env.example to backend/.env and frontend/.env.example to frontend/.env.local only if those destinations are absent. The root example is a reference. Restart after changes.

- APP_NAME, APP_VERSION, APP_ENV, DEBUG and LOG_LEVEL control metadata and local settings. Production with DEBUG=true is rejected. Tracebacks stay private even during debugging.
- BACKEND_HOST must be loopback. BACKEND_PORT defaults to 8000. Match API_V1_PREFIX and port to NEXT_PUBLIC_API_BASE_URL, which defaults to http://localhost:8000/api/v1. Public variables appear in browser code. Never put secrets there.
- FRONTEND_ORIGIN allows exactly http://localhost:3000 by default. Use that address in the browser. The numeric host is a different origin.

## Validate
```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\test.ps1
.\.tools\git\cmd\git.exe status --short --branch
```

The Git example uses the existing local tools. Use git directly with a PATH installation. The test script runs pytest, Ruff lint and format checks, ESLint, TypeScript and a production build. For browser verification, stop the API, reload the page, then restart the API and press Retry connection. The indicator also refreshes every 30 seconds.

## Troubleshooting
For port conflicts inspect Get-NetTCPConnection -LocalPort 3000,8000 before starting another server. If connection checks fail, open health directly and check origin and port settings. If a tool cannot be found, verify the versions in a new PowerShell session and rerun setup. See [limitations](docs/KNOWN_ISSUES.md) for dependency notices.

## Project documents

- Start with [current progress](docs/PROGRESS.md), [context](docs/PROJECT_CONTEXT.md) and [handoff](docs/HANDOFF.md).
- Review [requirements and journeys](docs/PRODUCT_REQUIREMENTS.md), [roadmap](docs/ROADMAP.md) and [decisions](docs/DECISIONS.md).
- Inspect [architecture](docs/ARCHITECTURE.md), [data model](docs/DATABASE_SCHEMA.md), [API](docs/API_CONTRACTS.md) and [Windows prerequisites](docs/TECH_STACK.md).
- Check [security gates](docs/SECURITY.md), [threat model](docs/THREAT_MODEL.md), [test report](docs/TEST_REPORT.md), [known issues](docs/KNOWN_ISSUES.md) and [changelog](docs/CHANGELOG.md).

Open the Markdown files in a Mermaid-capable viewer for diagrams. Each flow also has a text explanation. See [working rules](AGENTS.md) before editing.
