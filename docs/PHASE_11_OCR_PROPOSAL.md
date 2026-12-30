# Phase 11 OCR decision request
29 December 2026 · Synthetic local evaluation only

## Recommendation
Approve a small English printed-text trial with the [Tesseract 5.5.6 Windows x64 release](https://github.com/tesseract-ocr/tesseract/releases/tag/5.5.6) and the [English tessdata_fast model](https://github.com/tesseract-ocr/tessdata_fast). This is a candidate pin. No binary, language model, accuracy or runtime compatibility has been tested here. Verify the version and artifact provenance again before installation. No cloud processing, paid service, global PATH change or redistribution is proposed.

## Why add it
The existing pypdf reader can extract embedded PDF text. It cannot recognize printed text in a photo or scanned page. [Tesseract accepts images, not PDF input](https://tesseract-ocr.github.io/tessdoc/InputFormats.html). Use Pillow for PNG and JPEG, and the existing Windows.Data.Pdf renderer for scanned pages after testing it with synthetic fixtures. Keep each page number, document version, extraction method and pipeline revision. Use digital text where usable. Flag mixed pages for manual review if the embedded text is incomplete. Do not silently treat blank, unsupported or failed pages as complete.

## Windows and cost
- Local checks found 64-bit Windows, 15.37 GiB physical RAM, about 3.54 GiB available and 357 GiB free on C at inspection. No Tesseract command or standard Program Files executable was found.
- Proposed starting budget is one CPU worker, one page at a time, 1 GiB working memory target and 500 MiB disk reserve. No GPU required. Measure actual resource use before expanding. Cap rendered pixels, time and output size. Stop safely on timeout or resource pressure.
- Engine and English model license fees are ₹0. No API or recurring service fee. Existing machine time, electricity, local storage and maintenance still have costs.
- [Engine](https://github.com/tesseract-ocr/tesseract/blob/5.5.6/LICENSE) and [fast model repository](https://github.com/tesseract-ocr/tessdata_fast/blob/main/LICENSE) use Apache 2.0. Inspect bundled component licenses and notices before use. Preserve notices and defer redistribution pending review.

## Approval boundary
1. Allow only inbound retrieval of the upstream Windows x64 package and English model from the named project repositories. No records, credentials or workspace files leave this machine. No additional Python wrapper, package manager, paid converter, PyMuPDF or external OCR provider.
2. The upstream release notes identify an unsigned Windows installer. A verified source tag alone does not authenticate the executable. Check the release artifact against a publisher-provided digest or attestation before execution. Pin the model revision and verify its digest. Record the artifact IDs, SHA-256 values, installed version, license notices and language list. Stop if verification fails or Windows protection blocks execution. Never bypass protection. Prefer an isolated local directory, with per-user installation only if approved. No machine-wide changes.
3. Keep tools and models outside Git. Call the executable by absolute path with fixed arguments and no shell. Use local streams where possible. Restrict any temporary files to private storage and clean them after success or failure. Treat OCR output as untrusted text. Do not log document contents.
4. Process only an owner's explicitly selected ready, undeleted synthetic version. Recheck authorization and integrity before work and publication. Store encrypted derived pages and correction history separately. Do not grant access through OCR. A database migration for derived data will be described before application.

## Pilot and migration
Use labeled synthetic PNG, JPEG, digital PDF, scanned PDF and mixed-page examples. Measure field accuracy, page attribution, abstentions, runtime and peak memory. Exercise low contrast, rotated pages, invalid dates, denial, deletion, retries and worker failure. Compare original bytes before and after corrections. Distinguish OCR word scores from field confidence. No clinical interpretation. Handwriting, tables, poor scans and multilingual content require review. English results cannot establish accuracy in Indian languages.

Keep an interchangeable local reader. Switching engines creates a new derived revision and preserves original bytes and previous corrections. If package verification fails, continue with digital text only if directed and mark OCR incomplete. Alternatives are the installed English Windows OCR engine, with [desktop package identity limitations](https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr), or digital extraction plus manual entry. Defer other engines and language downloads to separate approval.
