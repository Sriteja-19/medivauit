# Changelog
## 2026-12-30 - Local release rehearsal
Added a Windows test and build gate, synthetic database backup and restore, HTTPS rollback probes and a [recovery guide](RELEASE.md).

## 2026-12-29 - Local release assessment
Added a 40-case answer evaluation, repeatable API, retrieval and reader benchmarks, and private response checks and browser timings. Documented release blockers. No application feature or schema change.

## 2026-12-29 - Platform operations and request tracking
Added owner requests, verification queue, aggregate monitoring, redacted JSON export, operator audit, reviewed session containment and a synthetic encrypted restore drill. Production access remains disabled. Added migration 0014 and extended emergency cache protection.

## 2026-12-29 - Local subscription simulation
Added configurable plan settings, one-time trials, mock checkout and invoice history, cancellation and simulated full refunds for patients and verified organization admins. Enforced plan-specific sizes on new claim checklists. Added migration 0013, signed test event verification and replay tests.

## 2026-12-29 - Private insurance organizer
Added policies, renewal previews, version-linked claim checklists and revisable organ donation preferences. Added migration 0012, owner API tests, Chrome workflow and ABDM research notes. No external services.

## 2026-12-29 - Phase 14 evaluation
Deferred agent execution and MCP. The local answer parser now withholds evidence if a response combines a selection with a tool or function request. Added synthetic worker and API regression checks.

## 2026-12-29 - Local document assistant
Added owner-only questions, quoted field summaries, date lookup, page links, conflict warnings, abstention and optional ratings. Migration 0011 adds minimal receipts and feedback. No training or external inference.

## 2026-12-29 - Search extracted pages
Added owner-only filtered search, page excerpts, keyword and character vector ranking and links to corrected transcriptions. Added synthetic relevance, access, stale result and audit failure checks. No migration or new package.

## 2026-12-29 - Local document review
Added English OCR, digital text extraction, page-specific suggestions, version-bound encrypted history and owner corrections to Vault. Added mixed PDF and image tests, a persistent correction check in Chrome and revision 0010.

## 2026-12-29 - Emergency drills
Added fictional Teams drills, mock notices, one-use summaries, administrator review, revision 0009 and API and Chrome checks. Added a standing instruction to save checkpoints before interruptions.

## 2026-12-29 - Family access
Added caregiver relationships, two-place enforcement, invitation acceptance with password confirmation, per-version downloads, mute settings, in-app reminders and patient activity. Added Family navigation, API tests and a two-profile Chrome scenario. Protected the shared test connection against overlapping savepoints.

## 2026-12-29 - Patient-controlled doctor access
Added revision 0007, consent decisions, withdrawal, private history and single-use encounter contributions. Shared the vault parser, scan and attachment handling. Added patient and doctor controls to Teams, updated public prototype copy and extended browser and PostgreSQL regression coverage.

## 2026-12-29 - Organization onboarding
Added revision 0006, reviewed passkey authentication, membership and invitation management, exact-ID match requests, patient decisions and category-only encounter drafts. Added Teams, updated the hospitals and privacy pages, expanded tests and pinned approved WebAuthn dependencies.

## 2026-12-29 - Synthetic record vault
Verified existing migration 0005 tables, encrypted storage, scanner, parser, owner APIs, dashboard Vault and timeline. Added vault table checks to readiness, audited early request denials and expanded denial and content tests. Updated local setup, security, contracts and phase evidence.

## 2026-12-28 · Patient dashboard
Added migration 0004, owner-only profile, preferences, emergency contact and timeline APIs. Updated verified registration, account navigation and tests. Added dashboard ID masking, profile editing, contact management and a timeline empty state.
## 2026-12-28 · Web authentication
Added responsive public navigation and information pages, registration, mock verification, sign-in, recovery, guarded account access, session renewal and logout. Added Chrome regression checks against PostgreSQL using a rollback fixture.
## 2026-12-28 · Local authentication
Added registration, verification, login, session inspection and rotation, logout, and password recovery. Migrations 0002 and 0003 add credential, challenge, rate, session, token and authentication event storage. Added restricted grants, local development OTP command, authentication tests and MFA design.
## 2026-12-28 · Database integration
Added local database configuration, synchronous sessions, migration 0001, users and patients, repository operations, synthetic seed and isolated integration tests. Readiness now checks database access and returns 503 on failure.
## 2026-12-28 · Application database access
Added scripts/check-local-db.py and provisioned the dedicated development database and restricted login. No backend connection or stored app password added.
## 2026-12-28 · Local PostgreSQL
Restricted PostgreSQL 18 to IPv4 and IPv6 loopback. Preserved postgresql.conf.before-loopback-20261228213622 alongside the original configuration outside Git.
## 2026-12-28 · Phase 01
Added environment examples, editor and ignore rules, local FastAPI service, versioned health checks, tests, locked dependencies, Next.js prototype, original SVG assets, live connection indicator and Windows setup, startup and test scripts. Updated installation, contracts and handoff notes.
## 2026-12-28
Created the planning baseline, environment inventory, proposed synthetic MVP, architecture, relational model, REST contracts, user journeys, emergency simulation, security gates, threat model and phased acceptance plan. No runtime changes.
