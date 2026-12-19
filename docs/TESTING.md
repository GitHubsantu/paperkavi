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
npm run bundle
git diff --exit-code -- app/static/css app/static/js
```

Pytest creates private temporary directories, never the configured shop database. Integration tests start Uvicorn on ephemeral loopback ports and call it with HTTPX. Empty upgrade, repeated upgrade, model drift, downgrade, health, host, traversal, schema and settings constraints must pass. Playwright tests Chromium at 360, 390, 768 and 1366 CSS pixels and checks navigation by keyboard. Set PK_SCREENSHOTS to a private temporary folder to inspect synthetic renders. Check both ICOs and both PNG dimensions.

CI targets Windows and Linux and audits dependencies. Phase 1 uses synthetic PDFs and images, checks malformed files, access control, quote expiry, recovery and manual payment. The Chromium flow creates a shop, submits mixed files at 360 px, verifies a download, approves, confirms UPI and enters a cash walk-in. For later phases add fake spooler failures, sandbox signatures, offline proxy and isolated restore tests. Device testing is a separate [qualification](PRINTING.md).

On Windows build the native agent before pytest per PRINTING.md. The pipe test skips without a Windows build. dotnet format whitespace printer-agent/src/PaperKavi.Agent.csproj --verify-no-changes checks the adapter. Repeat for printer-agent/tests/Agent.Tests.csproj. No tests dispatch a genuine job. Range and fake lifecycle coverage lives in tests/unit/test_print_plan.py and tests/integration/test_queue.py.

For scanner coverage run uv sync --locked --extra scan and uv run --extra scan pytest -q. Check a synthetic skewed quadrilateral, manual corners, ID dimensions, preserved PDF sources, invalid archive cases and optional tool absence. The Office argument test mocks process output. Follow EDITING.md for separate executable qualification.

tests/unit/test_photo.py validates decimal units, grid bounds, synthetic face placement, low-confidence fallback, GrabCut and PDF geometry rendered at 254 DPI. The mobile browser checks a three-photo PDF and undo. Physical print and portrait accuracy remain external checks. Install the scan extra before full mypy checks.

With a private .NET SDK, set DOTNET_ROOT to its installation directory and prepend that directory to PATH before running Python tests so spawned agents can find the runtime. Run python -m pytest tests/integration/test_payments.py for offline payment fixtures. The browser counter flow covers receipts and recorded refunds. See PAYMENTS.md for external checks.

Run npm run edge:test and npm run edge:check after npm ci --ignore-scripts. Verify issuer, Host, secret, CSRF and cookie restrictions with python -m pytest tests/integration/test_origin.py. Use CLOUDFLARE.md for the deployment smoke matrix.

Phase 7 checks in test_operations cover the role matrix, revocation, audit, duplicate entries, nonnegative stock, confirmed pickup, dispatch pause, reconciliation and CSV exclusion of user text. Browser checks cover keyboard focus, labels, translations and 375 px reporting. Human language review and a full accessibility audit remain pending.

Phase 8 uses python -m pytest tests/integration/test_maintenance.py for stopped backup, fresh restore, tamper refusal, job quarantine, retention and accounting preservation. Run python -m scripts.benchmark for the disposable fixture. See PERFORMANCE.md. Build the Windows archive twice and compare hashes. Extract into a separate directory, install against an empty private path, start, run health and check, stop and verify the station log. Restore into a third directory before trying any upgrade.

Revision 0007 exercises guest discount refusal, discount limits, final receipt amount, holiday blocking, protected replacement selection, quote immutability, approval reset, closed order tracking and retention, paid cancellation denial, copying print settings and browser decline confirmation.
