# Phase 14 | Bounded agents and MCP review
29 December 2026 | Synthetic Windows environment

## Decision
Defer both additions under the Phase 14 roadmap option. Keep search, page review and answers under the owner's direct control. Keep the model's executable tool set empty. No new dependency, server, public route, credential, data transfer, migration or service charge.

## Evidence and alternatives
[Prior tests](TEST_REPORT.md) measured Phase 12 hybrid recall@3 and reciprocal rank of 1.00 on 20 fictional queries. Keyword-only recall was 0.70. Search ranks pages across eligible records. Phase 13 operates separately on a single owner-selected version. There was no end-to-end benchmark of autonomous retrieval.

Phase 13 correctly handled 34 of 35 answerable examples. Direct extraction located the expected fields on all 35 labeled page sets. These measures differ because the extractor was given the target pages. Neither establishes an advantage for automatic planning. Both sets informed tuning. Warm inference p95 reached 5.00 seconds and excludes per-request startup. More calls could increase waiting time.

|Candidate|Existing path|Decision|
|---|---|---|
|Find a report and summarize it|Owner searches, opens the matching version and requests a cited summary.|Keep the owner selection. Automatic selection could choose a similarly named record.|
|Resolve conflicting dates|Show both sources and let the owner check them.|Do not choose or change a date automatically.|
|Share a result|Existing explicit consent workflow.|Keep record access separate from document text and model output.|
|MCP integration|Internal FastAPI operations already enforce owner scope.|No approved external client or missing integration requires a protocol adapter.|

## Current boundary and future evidence

|Control|Current behavior|Required before reconsidering execution|
|---|---|---|
|Tool allowlist|No tool catalog or dispatcher. The model selects evidence IDs.|Name each read operation and validate arguments and current owner scope server-side. Deny unknown tools and arbitrary destinations.|
|Step and time limits|Zero tool steps. At most one completion per answer. Startup and generation have separate 60-second limits.|Set and test an overall deadline, cancellation and a hard step count including retries.|
|Approval|An owner asks a question. A model response or document cannot authorize sharing.|Bind explicit user approval to the exact action, version and recipient. Reject expiry, replay and changed scope.|
|Audit|Existing receipts and API outcomes cover answers. No tool execution exists.|Test an action ledger for requests, denials and outcomes without raw content. Withhold on audit failure.|
|Failure|Unsupported questions and mixed tool selections abstain. Worker and audit failures withhold answers.|Exercise disconnects, revocation, partial completion and duplicate side effects before any action is enabled.|

## Reopening the decision
First identify an approved task with a measurable gap. Compare manual, deterministic and proposed bounded flows on fresh synthetic examples using completion accuracy, wrong-record rate, latency and cost. Require zero unauthorized or stale releases. Evaluate MCP separately if an approved client needs it. Any new software, data access or product change requires founder review. No agent or MCP safety certification is implied.
