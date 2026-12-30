# Windows readiness and approved stack
## Phase 13 | Approved CPU pilot
Verified the [proposal pins and publisher sources](PHASE_13_MODEL_PROPOSAL.md) on 2026-12-29. GitHub release b13793 CPU x64 ZIP and model Qwen3-1.7B-Q8_0.gguf at the specified Hugging Face revision matched both upstream and approved SHA-256 digests. Windows llama-server --version reported 1.2.0-dev, build 13793, commit e7cf04479. Runtime files under .tools/llama-b13793/runtime are checked against the verified ZIP, with the local model under private/models. No global install, machine service, PATH or driver change.
- Runtime MIT notice under .tools/llama-b13793/LICENSE. Bundled LICENSE-LLVM-OpenMP states Apache 2.0 with LLVM exceptions. Model card identifies Apache 2.0. The Qwen repository license URL tried returned 404, so the standard Apache license text is retained in .tools/llama-b13793/QWEN-APACHE-2.0.txt. Redistribution is outside this approval.
- CPU only, four threads, 4,096 context, one slot, at most 256 generated tokens, reasoning off. One ephemeral authenticated loopback endpoint per worker supports warm request timing. No public bind, tools, Web UI, remote inference, persistent prompt cache or prompt logs. Windows working set and available memory are sampled. Sustained process page faults are a conservative proxy for memory pressure, not a direct measure of disk paging. No new service fees.

## Phase 11 | English OCR
Founder approved local Tesseract and English data on 2026-12-29. Installed [Tesseract release 5.5.6](https://github.com/tesseract-ocr/tesseract/releases/tag/5.5.6) using the verified x64 installer with /S /CurrentUser and /D set to .tools/ocr-5.5.6/engine. Tested v5.5.6.20261219 and Leptonica 1.87.0. No PATH change required. eng and osd are bundled. The worker requests only eng. No cloud service, GPU or license fee.
- Unsigned tesseract-ocr-w64-setup-5.5.6.20261219.exe SHA-256 094084a2c183be3b2d834ae5e15a942ebb85695ea164b1364e50d650c931d7e8 and matching release SPDX inventory SHA-256 a6c07334b7b1c1ace36bf34e449d35eb6425d49f344f92d506df080050ed9bc7 verified against upstream GitHub release metadata before execution.
- [English model](https://github.com/tesseract-ocr/tessdata_fast/tree/87416418657359cb625c412a48b6e1d6d41c29bd) blob bbef4675053b5b468cdb477053e28b1c698ba08e. Both the standalone file and installed data matched SHA-256 7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2. Engine and model licenses are Apache 2.0. Keep the local license files and inventory. Bundled components include mixed license terms and entries without declared licenses. No redistribution approved.
- Existing pypdf, Pillow, Windows.Data.Pdf and DPAPI. No PyMuPDF or Windows OCR API. Installation is user-specific. Recheck the artifacts and registry state before installing elsewhere.

## Phase 03 · local password hashing
Python 3.14.11 on Windows x64. Approved argon2-cffi 25.1.0 and argon2-cffi-bindings 26.2.0 (MIT), cffi 2.1.1 (MIT-0), pycparser 3.12 (BSD-3-Clause) installed from binary wheels. Checked licenses with the pip metadata report. Existing CPU and RAM, no accelerator or external provider. Two concurrent 64 MiB hashes per process plus runtime overhead. No new fees. Monitor native wheel updates.

## Phase 01 verified inventory
Before setup, 6.23 GiB RAM and 368.23 GiB disk were available. Neither port was listening. No local environment, package files or Git repository existed. The WindowsApps Python alias provided no verified runtime.

Portable, project-local x64 tools were extracted under .tools. No system upgrades or global PATH changes. For matching installs use the [Python Software Foundation NuGet distribution](https://www.nuget.org/packages/python/3.14.11) 3.14.11 with pip 26.3 in python/tools, [Node 24.24.0](https://nodejs.org/dist/v24.24.0/) with npm 11.21.3 in node-v24.24.0-win-x64 and [MinGit 2.56.1.windows.2](https://github.com/git-for-windows/git/releases/tag/v2.56.1.windows.2) in git. Verify the Python signature and the archive checksums before use. Python uses PSF licensing, Node MIT with third-party notices and Git GPLv2.

- Python 3.14.11 approved by founder for Phase 01. FastAPI 0.169.1, Uvicorn 0.58.0, pydantic-settings 2.16.4. Pytest 9.2.0, pytest-cov 7.1.0, HTTPX 0.29.0 and Ruff 0.17.8. See backend/requirements for direct and resolved pins.
- Next.js 16.5.3, React and React DOM 19.3.1, TypeScript 5.9.3, Tailwind and its PostCSS plugin 4.3.5, PostCSS 8.5.35, ESLint 9.39.4 and eslint-config-next 16.5.3. See frontend/package-lock.json for the full tree. Playwright Core 1.66.1 ran separately from .tools with installed Chrome.
- Reviewed direct package registry metadata for license and engine compatibility. Direct Python packages use MIT or BSD terms. Frontend packages use MIT or Apache-2.0. Transitive legal review remains a release task.
- PostgreSQL 18 on Windows x64 with Python 3.14.11. Tested SQLAlchemy 2.1.10 and Alembic 1.20.1 (MIT), Psycopg and psycopg-binary 3.3.11 (LGPL-3.0-only), Mako 1.4.3 (MIT), MarkupSafe 3.0.4 (BSD-3-Clause) and tzdata 2026.6 (Apache-2.0). Licenses from pip metadata. Existing CPU and disk, no GPU or paid services. Maintain bundled driver libraries and review notices before distribution.

## Phase 00 historical inspection
Observed 28 December 2026. Windows 11 Home Single Language x64 build 26300, PowerShell 5.1 and VS Code detected. 15.37 GiB usable RAM, 5.40 GiB available at inspection. C drive had 368.55 GiB free. Empty project including hidden entries, no repository or local environment, no active venv or Conda indicator. Suitable for planning. Measure available memory again before model selection.

## Original prerequisite research
1. Before Phase 01 verify or install [Git for Windows](https://git-scm.com/download/win), a patched Python interpreter and [Node.js LTS with npm](https://nodejs.org/en/download). No Git, py, node or npm command found. Host python.exe resolved only to a WindowsApps alias. No matching runtime registration found. Avoid launching the Store alias as a version check.
2. Prefer Python 3.12 per brief. [3.12.10](https://www.python.org/downloads/release/python-31210/) was the final regular maintenance build. [3.12.16](https://www.python.org/downloads/release/python-31216/) is source-only. Confirm a trusted maintained Windows build or ask the founder to approve another supported minor before setup. Do not assume an old installer is current.
3. [Node 24 and 26](https://nodejs.org/en/about/previous-releases) are LTS candidates above the [Next.js minimum of 20.9](https://nextjs.org/docs/app/getting-started/installation). Prefer 24 pending package engine checks. In fresh PowerShell verify git --version, python --version, node --version and npm.cmd --version. Verify package licenses, transitive dependencies, Windows wheels and peer ranges, then lock tested versions.
4. Use the installed PostgreSQL 18 service for local development. See README.md for the isolated setup.
5. Before Phase 11 review [PyMuPDF licensing](https://pymupdf.readthedocs.io/en/latest/about.html) with counsel. AGPL or commercial terms require a deliberate choice. Defer use until cleared. Check Windows OCR binaries and model redistribution terms independently.

## Dependency timing
|Phase|Approved candidates, subject to exact version review|
|---|---|
|01–04|Python, FastAPI, Pydantic, Uvicorn, SQLAlchemy and Alembic from 02, Argon2id from 03. Next.js, strict TypeScript, Tailwind CSS, shadcn/ui, React Hook Form and Zod as needed.|
|01 onward|Ruff, Pytest, HTTPX, OpenAPI/Swagger, ESLint, Prettier, Vitest, Playwright. Postman optional with synthetic requests only. GitHub and Actions when authorized.|
|06–10|Local private storage interface, development OTP and notification mocks. Future private S3-compatible adapter.|
|11–14|PyMuPDF pending review, Tesseract, Sentence Transformers, pgvector, Ollama. Evaluate reranking, LangGraph and MCP only after measured need.|
|15–19|Provider abstractions, mock billing, authorized sandbox only. Deployment tooling subject to separate review.|

Estimated incremental local service fees INR 0/month on existing hardware using free tooling and mocks. Electricity, connectivity, specialist reviews, commercial licenses and hosting excluded. No paid API, Docker or new technology proposed. Improve compatibility by testing a clean install and recording the exact runtime and dependency matrix before pinning.

## Phase 06 local components
The workspace already contained ClamAV 1.5.5 for Windows x64, python-multipart 0.0.37, Pillow 13.0.0 and pypdf 7.4.2. Windows DPAPI uses the current user context. No packages installed, definition downloads initiated or paid services added during verification.

## Phase 07 approved dependency
Windows x64 Python 3.14 binary-only pip resolution checked before installation. PyPI metadata reported webauthn 3.1.0 (BSD-3-Clause), cbor2 6.3.0 (MIT), cryptography 51.0.1 (Apache-2.0 OR BSD-3-Clause), pyasn1 0.6.5 (BSD-2-Clause), pyasn1_modules 0.4.2 (BSD) and pyOpenSSL 26.5.1 (Apache-2.0). See https://pypi.org/project/webauthn/3.1.0/ and backend/requirements/constraints.txt. Local verification uses native browser passkey APIs. No service fee. A compatible authenticator is required for interactive use. Chrome tests use its virtual authenticator.
