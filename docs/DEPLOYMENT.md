# Development workstation

1. Use a supported Windows x64 system, Git and uv. Use a standard local account and an access-restricted local volume. See [quick start](../README.md).
2. Optionally set PAPERKAVI_DATA_DIR in PowerShell to an absolute local directory outside the checkout. Default is %LOCALAPPDATA%\PaperKavi or XDG_DATA_HOME/paperkavi on Linux. No network or synchronized folder. Set PAPERKAVI_TIMEZONE to an IANA zone if needed. The example file documents process variables and is never loaded automatically.
3. Stop processes, back up data, run uv sync --locked then uv run alembic upgrade head. Inspect uv run alembic current.
4. Run uv run python -m app owner and open http://localhost:8001/. Finish the one-time setup using setup-code.txt inside the private folder. Choose daily hours and rates in paise. Orders start paused. Uncheck the pause box to accept synthetic customer orders during hours. Keep both processes under the same account with identical configuration.
5. In a second shell run uv run python -m app. Check http://127.0.0.1:8000/health/ready and the shop page. Stop with Ctrl+C. A ready database can belong to a closed shop.

Development only. Windows startup service, least-privilege installer, rotating logs, update rollback and live deployment are pending. See [Cloudflare](CLOUDFLARE.md) for the optional private origin and Windows Tunnel service.
