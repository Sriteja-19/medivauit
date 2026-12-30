# ABDM research | 29 December 2026

Research only. No application, credential request, sandbox connection, external record transfer or production integration took place.

## What the published guidance covers

The National Health Authority describes an integration testing environment and distinguishes a Health Information Provider (HIP) sharing records from a Health Information User (HIU) requesting authorized records. The guide identifies separate milestones for the provider and user roles. See [NHA HIP and HIU guidance, pages 9-10](https://abdm.gov.in/strapicms/uploads/HIP_HIU_Guidelines_f85df336ec.pdf#page=9).

The guidance describes withdrawal and limits on use and retention under a consent artefact. See [NHA guidance, page 19](https://abdm.gov.in/strapicms/uploads/HIP_HIU_Guidelines_f85df336ec.pdf#page=19). The material was available in indexed excerpts. Direct PDF retrieval failed. Current onboarding rules, API versions, eligibility and exit checks remain unverified.

## Implications for MediVault

- A local patient UUID is only a MediVault identifier. Never infer an ABHA identity or enrollment from a policy, claim or account.
- Local patient uploads do not establish HIP status. Local consent and owner access do not establish HIU authority. Neither policy reminders nor donation choices should trigger any ABDM interaction.
- If a future sponsor needs exchange, define the exact participant role and record flow first. Reconfirm current onboarding and [sandbox exit instructions](https://sandbox.abdm.gov.in/docs/integration_and_exit_process) with NHA. Obtain separate founder, legal and security review before any external test.
- For an approved future synthetic trial, map identity verification, consent scope, purpose, expiry, revocation, retention and audit to the applicable specification. Test mismatched identities, stale permissions, replayed events and interrupted transfers. Require separate production authorization before any live use.

No estimates for certification costs or acceptance dates are implied. Local use remains independent of ABDM.
