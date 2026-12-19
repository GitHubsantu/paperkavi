# Phase log

## 0 · Foundation · 2026-12-19

- Inspected GitHub repository (empty, no branch history), zero-byte local README and no prior AGENTS. Initialized main and verified origin.
- Implemented status UI and brand, settings, migration, probes, CI and documentation. Decisions in adr/0001-local-first.md.
- Windows x64, Python 3.12.16. npm run css succeeded. Ruff lint and format passed, mypy passed on 13 files. python -m pytest -q passed 9 tests including HTTPX, live Uvicorn, empty migration, drift check, downgrade, keyboard and Chromium at four widths. Desktop and mobile captures inspected.
- External checks are separate. No hardware, real gateway, domain or production qualification. Verified main at 0b66afe489260fe468a114a3564b5113c134c58b. npm audit and pip-audit found no known vulnerabilities.
- Hosted Windows and Linux jobs passed on run 50500188492.

## 1 · Orders · 2026-12-19

- Implemented separated owner and customer listeners, first-run setup, password recovery, services, rates, opening hours, upload and preview, price and confirmation, owner approval and audited downloads, walk-in and tracking.
- npm run css and npm run bundle built local assets. npm audit and pip-audit reported no known vulnerabilities. Ruff lint and formatting passed. mypy and mypy --platform linux passed on 27 files. python -m pytest -q passed 24 tests locally. Chromium caught a form Origin issue fixed by sending only the origin in referrers. Retest passed including a 3-page PDF twice at 200 paise plus one colour image at 1000 paise, total 2200 paise. Verified manual UPI, cash walk-in, tracking, download and mobile rendering.
- Local synthetic use only. No live payments, physical printing or public access. See KNOWN_ISSUES. Verified remote main at 79dba366c334328216a314c43507111a497a0762.

Hosted Phase 1 Windows and Ubuntu jobs passed on run 50501475720.

## 2 · Print queue · 2026-12-19

Implemented range selection, duplex/N-up planning, per-side pricing, owner controls, simulation, durable jobs and attempts, bounded raster preparation and Windows GDI adapter. Windows x64 SDK 10.0.405 passed SHA-512 verification. Release build passed with zero errors and warnings. dotnet run --no-build --project printer-agent/tests -c Release passed all eight checks. dotnet format whitespace verified both projects. Ruff, mypy on Windows and with --platform linux passed. python -m pytest -q passed 47 tests, including authenticated pipe ping, a rejected submit without dispatch mode, queue restart and lost acknowledgement. No device accessed or job sent to a real printer. Hardware qualification remains pending. Verified main at 382caeb1fbebacb172ef534153e39c3839b79122.

Hosted Phase 2 Windows and Ubuntu checks passed on run 50502614786.

## 3 · Editing · 2026-12-19

Added revision-based PDF and image editing, per-page preview, optional OpenCV auto and manual perspective correction, card layouts and disabled-by-default conversion adapters. uv sync --locked --extra scan installed OpenCV and NumPy. Ruff, Windows and Linux-targeted mypy passed for 44 files. python -m pytest -q passed 59 tests on Windows with the scanner extra and agent build. Tested rapid preview changes, scan corner keyboard controls, PDF edits and undo at 360 px. Inspected rendered editor screenshots. pip-audit reported no known vulnerabilities. No real LibreOffice or Tesseract installed. Verified missing-tool paths and simulated Office invocation only. See EDITING.md for outstanding external qualification. Verified remote main at 4e1f1fa1c688a2f0d565029fc08a2d6125ed09b1.

Hosted Phase 3 Windows and Ubuntu checks passed on run 50503708519.

## 4 · Photo studio · 2026-12-19

Added generic presets, custom metric and inch dimensions, manual framing, optional local OpenCV suggestions and background masks, sheet capacity, cut guides and exact PDF placement. Reviewed licence and file digests in AI_MODELS.md. npm run css, Ruff lint and format, mypy for Windows and Linux targets passed. python -m pytest -q passed 63 tests with the scan extra, including PDF edge measurements at 254 DPI, manual fallback, synthetic CPU checks and a mobile browser sheet workflow. Inspected 360 px studio rendering. External printer and real portrait checks remain pending. Verified remote main at 6fadbc77e4ba7fabd26531765231081201e35d09.

Hosted Phase 4 Windows and Ubuntu checks passed on run 50504379370.

## 5 · Payments · 2026-12-19

Implemented revision 0005, manual payment receipts and refund records, optional UPI QR, disabled-by-default PayU and Razorpay test adapters, signed callbacks and owner reconciliation. Reviewed provider documentation linked in PAYMENTS. Ruff checks, formatting, mypy on Windows and Linux targets, locked Python dependency audit and python -m pytest -q passed (69 tests), including mocked provider transports, duplicates, delayed capture, crash recovery, amount mismatches and browser refund. No external checkout tested. Next run local Worker and tunnel boundary tests.

Verified Phase 5 remote main at d9f3a0b3466ad4b509d1222ae051564e086eab00. Ubuntu passed on run 50506193840, Windows was still running at last check.

## 6 · Edge and offline behavior · 2026-12-19

Implemented customer-only authenticated origin, Worker, tunnel configuration and runbook. npm run edge:test passed 5 checks including workerd streaming, failure and recovery. npm run edge:check completed dry run. npm audit found no vulnerabilities. Ruff and both mypy targets passed. python -m pytest -q passed 71 tests with one Starlette HTTPX TestClient deprecation warning. Inspected 360 px offline rendering and verified same-URL retry in Chromium. No real domain, tunnel service or deployment tested. D1 omitted.

Hosted Windows and Ubuntu passed for Phase 5 on run 50506193840 and Phase 6 on run 50506984320. Verified Phase 6 remote main at 4a377604edf9dced1fa4abb98fe35c11b6053e98.

## 7 · Counter operations · 2026-12-19

Revision 0006 adds staff roles, grant removal, revocation and audit, working reports, CSV totals, manual inventory, expenses, other cash sales, dispatch pause, pickup, private notes and order search. Added partial English/Hindi/Bengali support and opt-in visible-page status updates. Verified npm run css, 5 Worker tests, Ruff lint and format, both mypy targets and python -m pytest -q (76 passed with the same TestClient warning). Inspected 375 px reporting, checked labels, keyboard focus, watch toggle, bilingual text, role restrictions, refund accounting, pickup and stock limits. Human review, additional order lifecycle controls and external integrations remain open in KNOWN_ISSUES.md. Next harden local operations and test restore and installation.

Verified Phase 7 remote main at 2c9af51ba6b1c7f2390476e35e02a68f07e83668. Windows and Ubuntu passed on run 50507838304.

## 8 · Local hardening and handover · 2026-12-19

Added app.maintenance checks, stopped snapshots and restore with quarantined dispatch, bounded retention, a two-listener station with rotating lifecycle logs, station.cmd, private ZIP assembly and synthetic benchmarks. Updated operator guides and release, rollback and licensing checklists. Ran the base installer from an extracted Windows bundle in a separate directory with an offline cache. Both health endpoints passed and the station stopped cleanly. The installer account must also own the private data. Backup and restore checks use synthetic files only.

Ruff lint and format passed. Both mypy targets passed on 63 source files. python -m pytest -q passed 78 tests without warnings, including the revised HTTPX origin test. dotnet run --project printer-agent/tests -c Release --no-restore passed 8 checks. npm run css, bundle, edge:test (5 checks), edge:check and a local CycloneDX export passed. Runtime measurements are in PERFORMANCE.md. Review RELEASE_PROCESS.md before any external action. The precise pushed revision is available from git log and the checkpoint report.

Verified Phase 8 remote main at b040db91476d5e0fcddf69f06927aa77a9b1d5a8. Both hosted jobs passed on run 50508844162. Checked deterministic archive hashes and repeated a base installation and clean shutdown from the packaged snapshot.

## Phase 8 follow-up · Counter corrections and upgrade rehearsal · 2026-12-19

Added revision 0007, audited equal-page replacement with approval reset, pre-payment correction, rejection and cancellation, permission-gated walk-in discounts, copy-to-all settings and holiday closure. Cleanup now includes replacements and resolved orders. Tested a synthetic shop using two extracted Windows bundles, restored the 0006 snapshot into fresh storage, upgraded to 0007 and verified the shop and pause state. Restored another copy with the previous build, checked 0006 and verified integrity. npm run css, Ruff, mypy for Windows and Linux targets and python -m pytest -q passed (80 tests). Continue with remaining limitations and qualifications in KNOWN_ISSUES and RELEASE_PROCESS.

Verified remote main at acad27f5f4e8ba6c4208036bc63b9107c4e0b838 for the counter update. The npm SBOM command then exposed a missing root package version. Aligned the private asset manifest and lockfile with the application version and added lockfile inventory generation to CI. The local export listed 201 components. Worker tests (5), asset builds and diff checks passed. No dependency version changed.
