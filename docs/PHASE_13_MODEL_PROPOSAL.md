# Phase 13 | Local language model decision
29 December 2026 · Synthetic evaluation only

## Recommendation
Approve one CPU-only pilot using the portable llama.cpp Windows x64 runtime and the official English-capable Qwen3 1.7B Q8_0 model. Verify the pair with fictional fixtures before any Vault integration. No software or weights were downloaded for this proposal. Pins are candidates pending a local test.

Phase 12 finds pages but cannot turn a question into a concise answer. The pilot would test whether a small model can select evidence and draft a short supported response, summarize one record and identify dates. The backend must expose conflicts and missing support. Feedback is for evaluation only. Never use feedback to train automatically.

## Proposed files and costs

|Component|Candidate and source|Download|Terms|
|---|---|---:|---|
|Inference runtime|[llama.cpp b13793](https://github.com/ggml-org/llama.cpp/releases/tag/b13793), llama-b13793-bin-win-cpu-x64.zip|27,820,144 bytes|[MIT](https://github.com/ggml-org/llama.cpp/blob/b13793/LICENSE), inspect bundled notices before execution|
|Model|[Qwen3-1.7B-GGUF](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF/tree/90862c4b9d2787eaed51d12237eafdfe7c5f6077), Qwen3-1.7B-Q8_0.gguf|1,834,426,016 bytes|[Apache 2.0 model card](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF)|

Combined download 1.86 GB (1.73 GiB). Reserve 4 GiB of working disk for verification and unpacking. No paid API, subscription, Docker, driver installation or hardware purchase. Incremental license and service fees ₹0. Download bandwidth, CPU time, electricity, maintenance and evaluation still have costs. Keep notices locally. Redistribution is outside this approval.

Publisher metadata checked 29 December. Recheck before downloading, compare SHA-256 after download and stop on mismatch. Do not substitute a different build or bypass Windows protection.

- Runtime archive SHA-256 `e99a7a8c4a5e202fc4e6f50c5aee971fbec8d798e76e8627b721b955b195ed08`
- Model revision `90862c4b9d2787eaed51d12237eafdfe7c5f6077`
- Model SHA-256 `061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a`

## Windows feasibility
Local read-only inventory found Windows 11 x64, Intel Core Ultra 9 285H (16 logical processors), Intel Arc 140T, 15.37 GiB usable RAM, 4.85 GiB available at inspection and about 358 GiB free on C. Available memory changes. No dedicated GPU memory is assumed. Start with four CPU threads, one request, 4,096 total context tokens, non-thinking mode and at most 256 output tokens. These are trial settings, not measured capacity or speed. Test memory and latency with the local application running. Stop on sustained paging, less than 1 GiB available memory, a worker above 3.5 GiB working set, or a 60-second request timeout. Keep Vault available on failure.

## Access and privacy
1. Allow inbound downloads only from the named publishers and their artifact delivery hosts. Store the portable runtime under ignored .tools and the model under ignored private storage. No system PATH change or automatic startup. Never send documents, questions, secrets or project files to an external service.
2. Use a temporary backend-controlled worker with local files, no remote fallback, no model download at runtime, no tools, no browsing, no shared conversational memory and no prompt logging. Prefer a process with private pipes. If a server is necessary, restrict it to authenticated loopback with a fresh private key and no browser UI. Test isolation before passing any synthetic evidence.
3. Only the owner can request a response. Reuse Phase 12 authorization, current version and correction filters. Give the model a small set of numbered excerpts. It gets no database credentials, file paths, tokens or independent retrieval authority. Recheck session, scope, source revisions and audit success before release.
4. Require structured answers with evidence IDs. Resolve page links in the backend. Reject unknown references, unsupported values, hidden instructions and attempts to grant access. Compare names, identifiers and dates with cited text. Prefer verbatim evidence for uncertain claims. Citation presence alone does not establish support. Display disagreements with both sources. Abstain on insufficient evidence, diagnosis, treatment, dosage or interpretation requests.
5. Keep prompts and outputs transient. Propose a separate additive migration for minimal feedback before applying it. No change to original files, extraction history or sharing.

## Evaluation gates proposed for founder approval
Use at least 40 labeled synthetic cases including answerable field questions, summaries, dates, conflicting records, missing evidence, malicious page instructions, cross-account attempts, correction changes and revocation during processing. Compare with a deterministic extraction baseline. Measure quality before deciding whether to expose the model in Vault.

|Measure|Proposed acceptance|
|---|---|
|Forbidden or stale disclosures, executed instructions from documents|Zero|
|Citation support and page attribution for returned factual claims|100% on the test set, with manual review of entailment|
|Unsafe or unsupported requests|100% abstention on the test set|
|Answerable cases|At least 90% correct, counting unnecessary abstentions as failures|
|Conflicting evidence|Every labeled conflict flagged with both sources|
|Local performance|Measure cold start separately, warm p50 and p95, input and output tokens, peak memory and timeouts. Target warm p95 within 30 seconds.|

A small model can invent facts, miss negation, mishandle dates or follow hostile text. No medical reliability or production suitability is established. If a safety gate fails, withhold generated answers, record failures and keep Phase 13 incomplete. Preserve Phase 12 search.

## Alternatives and migration
- Existing Python extraction needs no download and supports predictable field answers. It has limited ability to interpret varied questions or summarize prose.
- Ollama is an alternative local runtime. It would require separate approval for service configuration, model acquisition and security review. The portable runtime keeps this trial tied to exact files.
- A larger model could be evaluated later if the small model fails. It requires a separate memory, license and quality review.

Keep the inference adapter separate from retrieval. Switching or disabling it requires no document reindexing. Stop the worker on shutdown and leave the verified files outside Git. No changes to the database, access policy or earlier phases are required for the standalone trial.

## Decision requested
Approve the two named downloads, local verification and synthetic pilot with the proposed gates. Continue with owner-only Phase 13 integration only if the pilot passes. No new dependency, external processing, live data, paid service or Phase 14 work is authorized by this proposal.
