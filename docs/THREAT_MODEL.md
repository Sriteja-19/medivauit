# Threat model
Protect patient confidentiality, document integrity, audit integrity and availability. Treat the browser, staff input, files, models and provider callbacks as untrusted. Boundaries run from portal to API, policy to database, storage to parser, retrieval to model and providers to application.

|Priority and adversary|Failure|Required control and synthetic test|
|---|---|---|
|Critical, another patient|Direct object reference reveals a version|Query by authorized patient and parent. Swap each ID on detail, list and download requests and assert zero content.|
|Critical, insider|Cross-clinic read or obsolete role|Recheck membership and purpose. Switch tenant and deactivate staff mid-session. Deny both.|
|Critical, former recipient|Revoked consent survives in cache, jobs or search|Invalidate derived access, recheck before response. Revoke during retrieval and assert no chunks, citations or download.|
|Critical, impersonator|Wrong patient or emergency misuse|Require strong match and bounded policy. Test duplicate phone, refusal, outage, replay and expired session.|
|High, account abuser|OTP guessing, enumeration or token theft|Generic responses, throttles, MFA and rotation. Verify rate limit, expiry and family revocation.|
|High, uploader|Parser compromise, disguised file or resource exhaustion|Quarantine, scan, isolate and limit processing. Test synthetic malformed files, size cap and scanner failure.|
|High, document author|Embedded instructions trigger tools or false claims|Treat evidence as data. Restrict tools and enforce authorization outside AI. Test conflicting pages, unsupported prompts and abstention.|
|High, operator|Logs, notifications or backups disclose records|Redact, limit access, encrypt and audit. Search synthetic markers in logs and previews. Test restricted restore.|
|High, privileged user|Tampering with audit history or originals|Append-only events and immutable versions. Reject update attempts and verify integrity on read.|
|High, external caller|CSRF, XSS, SQL injection or SSRF|Check origin and CSRF token, encode output, bind SQL and limit destinations. Test invalid requests without outbound access.|
|High, outage|Policy or storage failure leads to disclosure or delayed care|Fail closed and show independent fallback. Disable dependencies during simulation.|
|High, payment sender|Forged or duplicate entitlement|Verify signature and unique event. Replay test event and preserve essential patient access.|

Priorities reflect potential harm, not measured likelihood. Review with security, product and clinical owners at each boundary change. Residual risks include authorized copying, identity errors and model mistakes. Require independent review before live use.
