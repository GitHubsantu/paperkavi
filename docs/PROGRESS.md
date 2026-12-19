# Phase log

## 0 · Foundation · 2026-12-19

- Inspected GitHub repository (empty, no branch history), zero-byte local README and no prior AGENTS. Initialized main and verified origin.
- Implemented status UI and brand, settings, migration, probes, CI and documentation. Decisions in adr/0001-local-first.md.
- Windows x64, Python 3.12.16. npm run css succeeded. Ruff lint and format passed, mypy passed on 13 files. python -m pytest -q passed 9 tests including HTTPX, live Uvicorn, empty migration, drift check, downgrade, keyboard and Chromium at four widths. Desktop and mobile captures inspected.
- External checks are separate. No hardware, real gateway, domain or production qualification. Record the pushed SHA at the following checkpoint.
- Next gate is the Phase 1 local order and approval flow.
