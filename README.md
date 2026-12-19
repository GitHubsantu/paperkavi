# PaperKavi

**Smart Print. Simple Life.** A local-first application for small print shops in India. The Windows shop PC will hold documents, orders and the print queue. The current foundation serves a responsive closed-shop page and separate liveness and database readiness checks. Order intake and printing are disabled.

![PaperKavi closed storefront in Chromium](docs/screenshots/closed-1366.png)

## Run locally

Use Git, [uv](https://docs.astral.sh/uv/) and Python 3.12 on a supported Windows x64 system. uv can install Python. From the checkout in PowerShell run

```powershell
uv sync --locked
uv run alembic upgrade head
uv run python -m app
```

Open [the local shop](http://127.0.0.1:8000/) and [check readiness](http://127.0.0.1:8000/health/ready). Stop with Ctrl+C. A ready database and a closed shop are compatible. Keep the listener private.

FastAPI serves Jinja templates and prebuilt Tailwind CSS. SQLAlchemy uses SQLite WAL under %LOCALAPPDATA%\PaperKavi on Windows. Set PAPERKAVI_DATA_DIR outside the checkout and PAPERKAVI_TIMEZONE in the process environment as needed. See [.env.example](.env.example). [Back up](docs/BACKUP_RECOVERY.md) before migrations.

## Verify and develop

Run `uv run playwright install chromium --only-shell` then `uv run pytest -q`. [Testing](docs/TESTING.md) covers Ruff, mypy and optional asset rebuilding with Node 24 and npm. No printer, payment provider or public domain required.

See [documentation](docs/README.md), [architecture](docs/ARCHITECTURE.md), [Windows operation](docs/DEPLOYMENT.md), [planned Cloudflare setup](docs/CLOUDFLARE.md), [troubleshooting](docs/TROUBLESHOOTING.md) and [progress](docs/PROGRESS.md). Report non-sensitive issues through GitHub and vulnerabilities [privately](SECURITY.md). No open-source licence has been granted. This is development software.
