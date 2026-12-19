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
- Local synthetic use only. No live payments, physical printing or public access. See KNOWN_ISSUES. Next implement Phase 2 and record the Phase 1 push SHA.
