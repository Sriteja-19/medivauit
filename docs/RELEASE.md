# Local release and recovery guide

## Run the synthetic pipeline
Use the Windows workspace owner, existing backend virtual environment, local PostgreSQL 18 binaries, configured synthetic test service, ClamAV definitions and installed frontend dependencies. Stop frontend development before building. From the root run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\release-local.ps1`. Keep private/ local and restricted to the owner. Never use patient data. The normal tests use the existing test database. The subsequent rehearsal has no database URL input and excludes port 5432.

1. scripts/test.ps1 runs pytest, Ruff, ESLint, TypeScript and the Next build. Any nonzero result stops promotion. This manual local pipeline has no remote trigger, upload or deployment token.
2. backend/release_database.py starts a fresh loopback cluster with random credentials, confirms its data directory and migrates only its source to 0014. The bootstrap owner handles migration and recovery. The API uses a separate role.
3. backend/rehearse_release.py registers a fictional patient, verifies mock OTP, scans a sample, reads it back and logs out. The custom schema dump passes through memory into a Windows DPAPI envelope under private/. A truncated copy must fail. Check the digest, restore in one transaction to a fresh target, then compare migration, table names, row counts and ordered row digests. Roles already exist in this cluster.
4. Trust the temporary certificate only inside the probe. Require rejection without trust, healthy baseline, anonymous and revoked 401 responses, secure HttpOnly cookies, exact owner bytes with no-store and patient admin denial. An empty candidate database must produce readiness 503. Stop it, restart the previous configuration on the same port and repeat checks. Only exit zero with cleanup and the final pass message counts.

## Failure handling
Stop on any unexpected result. Keep traffic off the candidate. For isolated diagnosis run `.\.venv\Scripts\python.exe -u rehearse_release.py` from backend. If startup fails check process permissions and available loopback ports. After interruption inspect only the matching private/rehearsal-* folder. Use PostgreSQL 18 pg_ctl status with -D pointing at that exact cluster and confirm its path and temporary port before pg_ctl stop -m fast -w with the same -D. Never stop the installed service. Restrict leftover keys, logs and data until reviewed. Repeat with fresh synthetic data.

This tests the same API code under two configurations, with downtime. It does not switch binaries, undo migrations or deploy the frontend. A schema dump excludes global roles, other schemas and external files. The source and target share a host, cluster and Windows identity. Loss of that identity can make records unreadable. Timings exclude provisioning and scanning and set no recovery objective.

## Monthly planning scenarios
Illustrative INR allowances chosen for comparison, without vendor quotes or purchase approval. Assume one low-volume synthetic environment, no hosted inference. Exclude tax, labor, support and variable bandwidth.

|Option|Arithmetic per month|Limits|
|---|---|---|
|Existing workstation|INR 0 new service spend|Power and hardware already local. Single failure domain. Recommended for current demonstrations only.|
|Single private staging VM|INR 3,000 compute + 500 backup + 500 monitoring = 4,000|Operator maintains database and patches. One host failure interrupts service.|
|Separate staging services|INR 3,000 app + 5,000 database + 1,000 private storage and backup + 1,000 monitoring = 10,000|Requires portable key protection, network isolation, tested recovery and regional quotes.|

## Approval checklist before live use
Keep release closed until each owner records dated evidence against the same revision. No approval is implied by a green run.

- [ ] Founder authorizes Git actions and budget separately. Build immutable artifacts from a clean reviewed revision and verify their identity before promotion.
- [ ] Operations rehearses private staging with trusted TLS, secrets rotation, blocked public storage and isolated identities. Test frontend and API together, traffic draining and rollback to the previous artifact with compatible schema. Freeze writes on incompatibility and reconcile newer transactions before switching databases.
- [ ] Recovery owner defines acceptable data loss and downtime, schedules encrypted independent backups, tests lost-host and key recovery and reconciles roles, files, audit history and session revocations before reopening access.
- [ ] Independent security reviewer verifies identity delivery, authenticator and operator controls, access denials, incident response and penetration test findings.
- [ ] Privacy and clinical reviewers sign off on purposes, consent, retention, patient requests and clinical boundaries. Resolve remaining [evaluation blockers](PHASE_18_EVALUATION.md), including load and accessibility, before founder release approval.
