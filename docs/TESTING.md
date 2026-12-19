# Verification

Use the [quick start](../README.md). Chromium is for tests and asset generation. On Linux include --with-deps when installing the browser if its libraries are missing.

```powershell
uv run playwright install chromium --only-shell
uv run ruff check app tests scripts migrations
uv run ruff format --check app tests scripts migrations
uv run mypy
uv run pytest -q
npm ci --ignore-scripts
npm run css
git diff --exit-code -- app/static/css
```

Pytest creates private temporary directories, never the configured shop database. Integration tests start Uvicorn on ephemeral loopback ports and call it with HTTPX. Empty upgrade, repeated upgrade, model drift, downgrade, health, host, traversal, schema and settings constraints must pass. Playwright tests Chromium at 360, 390, 768 and 1366 CSS pixels and checks navigation by keyboard. Set PK_SCREENSHOTS to a private temporary folder to inspect synthetic renders. Check both ICOs and both PNG dimensions.

CI targets Windows and Linux and audits dependencies. For later phases add synthetic malformed documents, cross-session denials, stale quotes, fake spooler failures, sandbox signatures, offline proxy and isolated restore tests. Device testing is a separate [qualification](PRINTING.md).
