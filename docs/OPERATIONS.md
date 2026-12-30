# Local operations guide
29 December 2026 | Synthetic Windows environment only

## Designate a platform operator
The dashboard is disabled by default. The account must have an active Admin membership with a reviewed current-generation passkey. Its existing clinical permissions do not change. A trusted local maintainer handles designation. Do not use a patient-facing form to grant it.

1. In Teams enroll the test administrator. Independently check the membership and current key with the existing backend review_staff.py command. Keep its review decision outside the web application.
2. For an explicitly designated operator only, set OPERATOR_MEMBER and OPERATOR_FACTOR in ignored backend/.env to the reviewed membership UUID and key reference UUID respectively. Never use a login, password, actual credential or patient ID here. Keep these references out of Git. Restart the local backend after private configuration changes.
3. Unlock that organization in Teams using its verified passkey. Choose Open operations. A mismatch, disabled membership, credential replacement or expired five-minute unlock denies further access. Remove both settings and restart to disable the designation. Keep the machine and operator account restricted.
4. For an isolated demo, scripts/check-auth.cjs configures only its synthetic test identity through the existing test fixture pipe. It does not modify development settings.

## Daily review
The dashboard shows recorded outcomes for the previous 24 hours. Check denial and failure increases against the local request log. Requests without a committed audit row cannot appear here. A failure to load is not evidence of zero events. Export counts only after confirming the destination. The JSON contains the time window and three counts. Never attach private settings, logs or Vault files.

Review pending membership IDs through review_staff.py. Compare the organization, staff role, test identity and current key independently. Defer a mismatch. The queue shows at most 50 pending enrollments. Approval and rejection remain in the trusted terminal.

Review the oldest 50 active cases from other accounts. Request IDs are opaque. Verify the reference and kind before acting. Support can be closed after review. Flag export and erasure requests for manual follow-up. A referral records a local status only. No external task, contact, delivery or deletion occurs. The same account cannot process its own request.

## Incident exercise
1. Record the synthetic case ID, times and observed symptom in a restricted incident note. Avoid copied logs, identifiers from unrelated accounts and record contents.
2. For a requested session sign-out, start review and confirm revocation. The backend derives the target from that case and invalidates existing login families. A failed transaction leaves the case and sessions unchanged. Refresh and investigate before retrying. No other case type permits containment.
3. Check that old sessions receive 401. This is session containment only. A compromised credential needs the separate recovery flow, followed by independent passkey review if applicable. A new successful login does not prove that an incident has been resolved.
4. Record the test outcome, notify the responsible local reviewer through an approved process and close the contained case after review. No notifications are sent by this exercise. Keep production incident ownership, professional review and reporting decisions separate.

## Recovery and retention boundaries
From backend run .venv Python -m pytest tests/test_operations.py -k "restricted_restore or incident" -q on the configured Windows account. The test seals a generated image using Windows DPAPI, reads an isolated copy and verifies SHA-256 before re-ingesting it in a rollback-only test transaction. It rejects truncation and an incorrect expected digest. A second owner cannot download the result. Scan verdicts are controlled for this test. This does not restore PostgreSQL, a whole Windows profile or a lost key. A separate infrastructure restore remains for Phase 19.

|Data|Local treatment and unresolved decisions|
|---|---|
|Original bytes and text|Windows user-scoped protection. Deletion requests hide content. Do not purge without separate retention review.|
|Case and audit metadata|Restricted database fields without clinical free text. The app can append history. No automatic purge. The 24-hour view is a reporting window only.|
|Export|Only aggregated counts. Local downloaded files remain under the operator's control. No background transfer.|
|Logs and credentials|Keep ignored files private. Request logs contain time, event, request UUID and status. Never send secrets or real incidents through the synthetic queue.|

The runtime still shares a database identity across modules and relies on backend authorization. This pilot cannot establish production isolation, regulatory compliance or a retention schedule.
