# Resume here

PaperKavi is a local-first Windows print-shop application. GitHubsantu/paperkavi started empty on main. Phase 0 supplies FastAPI and Jinja status, local compiled Tailwind, external SQLite and revision 0001_shop, brand assets, pytest and CI. The customer app binds 127.0.0.1 port 8000. No real operations authorized. See AGENTS.md, PROGRESS and ROADMAP.

Check git status --short --branch, git log -3 --oneline and git remote -v. Run uv sync --locked, uv run playwright install chromium --only-shell, uv run pytest -q and follow TESTING. Local boot uses uv run alembic upgrade head then uv run python -m app. The workspace may use .tools/bin/uv.exe and .venv/Scripts/python.exe on Windows.

Next implement Phase 1. Start with a separate owner listener, safe first-run account, authenticated session and rate setup, then guest intake and verified private preview, expiring quotes, approval, manual payment and tracking. See API and DATABASE. Keep device and external connections disabled.
