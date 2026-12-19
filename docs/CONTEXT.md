# Resume here

PaperKavi is a local-first Windows print-shop application. GitHubsantu/paperkavi started empty on main. Phase 0 supplies FastAPI and Jinja status, local compiled Tailwind, external SQLite and revision 0001_shop, brand assets, pytest and CI. The customer app binds 127.0.0.1 port 8000. Phase 1 adds revision 0002, app/portal.py, admin.py and services for owner setup, private orders, manual payments and browser tracking. Run uv run python -m app owner separately at localhost port 8001. No real operations authorized. See AGENTS.md, PROGRESS and ROADMAP.

Check git status --short --branch, git log -3 --oneline and git remote -v. Run uv sync --locked, uv run playwright install chromium --only-shell, uv run pytest -q and follow TESTING. Local boot uses uv run alembic upgrade head then uv run python -m app. The workspace may use .tools/bin/uv.exe and .venv/Scripts/python.exe on Windows.

Phase 2 uses migration 0003, app/printing and printer-agent. Run dotnet run --project printer-agent/tests -c Release to build the Windows agent and run checks. Use uv run python -m app.printing.worker simulate --once for queued simulations. Next implement Phase 3 non-destructive editing and isolated conversion. Preserve quoted revisions and invalidate stale carts. See PRINTING, API and DATABASE. Keep real dispatch off.
