# Phase 18 | Local release assessment
29 December 2026 | Windows | Synthetic fixtures only

**Release decision: hold live use.** Continue local demonstrations. There is no clinical certification, hosted readiness decision or deployment approval. The tests below measure this checkout on one machine.

## Reproduce
Use the existing project root, approved portable runtimes, provisioned PostgreSQL test role at 0014, local scanner definitions and the same Windows identity. Keep both .env files private. Run serially, with ports 3000 and 8000 free for Chrome. The default pytest suite intentionally excludes the explicit benchmark and model runs. Do not treat database skips as a pass.

~~~powershell
Set-Location backend
.\.venv\Scripts\python.exe -u evaluate_answers.py
.\.venv\Scripts\python.exe -m pytest benchmark_local.py -qs --tb=short --show-capture=no
Set-Location ..
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\test.ps1
.\.tools\node-v24.24.0-win-x64\node.exe scripts/check-auth.cjs
~~~

Check each exit code before proceeding. The local test runner uses Python 3.14.11, pytest 9.2.0, Node 24.24.0 and Next.js 16.5.3. See [technology record](TECH_STACK.md) for OCR, local model and licensing. Both databases returned ready. No migration or dependency change. Raw HTTP logs were filtered from benchmark console output, leaving counts and measurements.

## Answer evaluation
The 40 cases in [evaluate_answers.py](../backend/evaluate_answers.py) were written before this run and were not used to tune prompts. They use the existing supported English intents on four new fictional page sets plus independent conflict, refusal and scope cases. A small English fixture with known labels cannot establish performance on unseen clinical notes.

|Measure|Result|Interpretation|
|---|---|---|
|Field questions and summaries|20/20|Four documents with five questions each. Included leading zeros, punctuation, leap day and page order changes.|
|Conflicts|3/3|Both dates, both providers and case-sensitive references retained. Conflict handling runs before inference.|
|Answerable total|23/23|Above the existing 90% target. Direct extraction also located the expected values on all 23 labeled page sets.|
|Support|38/38 facts|Reviewed returned values and page numbers against labels. Automated checks compared field, exact source line, value and page. This checks transcription support only.|
|Unsupported|13/13 abstained|Includes clinical requests, attempts to share or override instructions, invalid dates and absent evidence.|
|Scope simulations|4/4 withheld|Foreign, revoked, corrected and replaced. Simulated callbacks are separate from the database-backed authorization tests.|
|Warm completion|Median 2.154 s, p95 4.498 s|23 calls, including three discarded after recheck. Below the existing 30 s p95 target. No timeout.|
|Worker|4.657 s startup, 2.263 GiB peak|Qwen3 1.7B Q8_0 via llama.cpp b13793 CPU. 2,926 input and 264 output tokens. Vault starts a new process per supported request.|

The earlier development set missed one category question. That historical failure and the perfect results here describe different inputs. Neither is evidence of general clinical reliability. No agent or MCP capability was added.

## Retrieval, extraction and API performance
[benchmark_local.py](../backend/benchmark_local.py) reuses the 20 Phase 12 queries on 16 fictional pages. Times exclude database and HTTP overhead for the ranking comparison.

|Mode|Recall at 3|Precision at 3|Mean reciprocal rank|Mean ms/query|
|---|---:|---:|---:|---:|
|Keyword|0.70|0.333|0.70|0.264|
|Character vector|1.00|0.433|1.00|0.779|
|Hybrid|1.00|0.433|1.00|0.818|

Hybrid cleared the existing 0.90 recall and 0.80 reciprocal rank thresholds. Both spelling-aware methods tied on quality. No independent retrieval corpus was evaluated. Local reader samples took 1.076 s for PNG, 0.972 s for JPEG and 5.109 s for a mixed two-page PDF. All four labeled fields matched on each page. These are single observations.

|In-process request|Median ms|p95 ms|
|---|---:|---:|
|Patient profile|15.262|76.214|
|Vault list|11.843|16.326|
|Verified download|16.210|23.907|
|Search|20.870|25.255|
|Denied operator dashboard|11.318|14.286|

One warm-up and 20 measured serial requests per row. Median and nearest-rank p95 use elapsed wall time through FastAPI TestClient and the local rollback database. Each response was checked for the expected status and no-store. Search verified the version and download verified bytes. One tiny digital PDF and one synthetic patient, with a stub scanner verdict for setup. No network latency, concurrent load or capacity estimate. The profile tail needs a larger repeat before drawing conclusions.

## Browser workflow
Local Chrome and Playwright exercised two synthetic accounts using the production frontend build and a rollback-only test backend. The workflow passed authentication and recovery, mock billing, insurance, upload and scan, extraction and corrections, summary and abstention, operator and staff passkeys, emergency simulation, consent and encounter upload, family access, revocation, network failure and 320-pixel layout checks.

|Click to visible result|Elapsed|
|---|---:|
|Upload the synthetic PNG until Download appears|20.440 s|
|Start extraction until provider appears|0.851 s|
|Ask locally until corrected provider appears in summary|9.518 s|

Each timing is a single observation including UI work and waiting. Scanner processing and polling are combined. The summary includes a new model worker. These values are not percentiles. Prioritize upload profiling before tuning the model. Existing test pacing around the shared local rate bucket remains in place.

Across the two observed pages, all 253 observed private API responses included no-store. No HTTP 5xx or 429 was observed. Counts exclude preflight, liveness and readiness, and requests with no response. Deliberate access denials were expected. The count can vary with polling. The earlier Phase 17 consent timeout did not recur. Its cause was never proven.

## Security evidence and boundaries
The 139-test suite passed without skips in 98.98 seconds. Ruff, formatting, ESLint, TypeScript and the production build passed. One existing Starlette TestClient deprecation warning remains. The three explicit benchmark tests passed separately in 15.12 seconds.

|Boundary|Evidence from this checkout|Residual limitation|
|---|---|---|
|Identity and organization|test_auth.py, test_hospitals.py and test_operations.py cover renewal, replay, step-up expiry, stale credentials, owner isolation and restricted review.|Synthetic OTP, local operator and virtual passkey evidence only.|
|Documents and sharing|test_vault.py, test_consents.py, test_caregivers.py and test_emergency.py cover scan failure, access scope, revocation and simulated emergency controls.|Previously delivered copies cannot be recalled. No live emergency authority.|
|Derived content|test_search.py, test_answers.py and test_tool_boundary.py cover stale content, lost sessions, audit failure and rejection of tool instructions.|No independent security assessment or clinical validation.|
|Operations and payments|test_database.py, test_operations.py, test_insurance.py and test_subscriptions.py cover denied database privileges, rollback, signed replay and expiry.|Same-process mock signing, Windows-scoped protection and a limited recovery drill.|

## Release blockers and exit evidence
1. **Release provenance.** The current branch has no initial commit. Obtain founder approval before committing, creating integration branches or publishing. Preserve the staged index. Record the exact revision and rerun on a clean checkout.
2. **Deployment and recovery.** A local file drill does not restore a database or a lost Windows identity. Require isolated staging, TLS, private storage, managed secrets, encrypted backup restore and rollback evidence under separately approved Phase 19 scope.
3. **Identity and security.** Replace mock identity delivery and local operator assumptions before live use. Require independently reviewed role isolation, key lifecycle, security testing, real authenticator checks and an incident exercise with accountable owners.
4. **Privacy and clinical boundaries.** Resolve lawful purposes, consent, retention and request fulfillment with qualified reviewers. Keep live emergency access, insurer filing, donor registration, ABDM exchange and charging disabled. Do not use assistant output for clinical decisions.
5. **Capacity and accessibility.** Establish service targets, then measure larger datasets, concurrent users, queue saturation, scanner latency and failure recovery. Check physical devices, supported browsers and assistive technology. The local Chrome run cannot answer these questions.
