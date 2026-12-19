# Working in PaperKavi

Read docs/CONTEXT.md and docs/PROGRESS.md first. Check git status, origin, branch and history. Preserve unrelated changes. The owner supplied the master requirements on 2026-12-19. See docs/REQUIREMENTS.md, docs/ROADMAP.md, docs/API.md and docs/adr for implementation decisions. Work in phase order and document deviations.

Use Python 3.12 and uv sync --locked. Run uv run alembic upgrade head against a disposable external data directory, uv run python -m app for local development, npm ci --ignore-scripts and npm run css for asset changes. See docs/TESTING.md for checks. Keep business decisions in services, validate at boundaries, use integer paise, explicit migrations and UTC timestamps. No implicit database upgrades at startup.

Keep private files, runtime state, secrets and caches out of Git and public static paths. Use synthetic data only. Keep owner and customer listeners separate. Never trust proxy headers, user prices, filenames, payment success screens or spool submission as completion. No live printing, payments, deployment, licence grant, publication or release without owner authorization.

For every phase, meet the roadmap gate, run tests and static checks, review diff and staged contents for sensitive data, update README, CHANGELOG, context, progress, roadmap and affected references. Commit with a conventional phase subject. Push to the verified GitHubsantu/paperkavi origin on main unless protected, then use a PR. Never force push. Compare remote and local SHAs. Report checks and outstanding qualifications, record the SHA at the next checkpoint. Keep a local checkpoint and report any access failure.
