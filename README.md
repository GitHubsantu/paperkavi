# PaperKavi

**Smart Print. Simple Life.** A local-first application for small print shops in India. The Windows shop PC will hold documents, orders and the print queue. The local application supports local owner setup, guest and walk-in orders, PDF and image previews, A4 page selection, duplex and N-up pricing, approval, manual cash or UPI confirmation and private tracking. Use synthetic files only. [Printing](docs/PRINTING.md) includes a persistent simulation queue and a Windows adapter awaiting physical qualification. [Payments](docs/PAYMENTS.md) include manual receipts, refunds, optional UPI QR and sandbox-only gateway adapters. The optional [Cloudflare gateway](docs/CLOUDFLARE.md) has local runtime tests. No live gateway or public deployment.

![Customer storefront](docs/screenshots/store.png) ![Quote review](docs/screenshots/review.png)

## Windows station

See [installation and operation](docs/DEPLOYMENT.md), [owner guide](docs/OWNER_GUIDE.md) and [customer guide](docs/CUSTOMER_GUIDE.md). The private Windows bundle supports install, start, health, stop, hourly file retention and [tested backup and restore](docs/BACKUP_RECOVERY.md). Review [limitations](docs/KNOWN_ISSUES.md) and [qualification](docs/RELEASE_PROCESS.md) before any pilot.

## Run locally

Use Git, [uv](https://docs.astral.sh/uv/) and Python 3.12 on a supported Windows x64 system. uv can install Python. From the checkout in PowerShell run

```powershell
uv sync --locked
uv run alembic upgrade head
uv run python -m app owner
```

Visit [owner setup](http://localhost:8001/) on this PC. Copy the one-time code from setup-code.txt in your private data folder. Configure hours and rates and clear **Pause customer orders** when ready. Run `uv run python -m app` in a second PowerShell window with the same environment. Open [the local shop](http://127.0.0.1:8000/) and [check readiness](http://127.0.0.1:8000/health/ready). Stop both processes with Ctrl+C. A ready database and a closed shop are compatible. Keep the listener private.

FastAPI serves Jinja templates and prebuilt Tailwind CSS. SQLAlchemy uses SQLite WAL under %LOCALAPPDATA%\PaperKavi on Windows. Set PAPERKAVI_DATA_DIR outside the checkout and PAPERKAVI_TIMEZONE before setup. PAPERKAVI_QUOTA_BYTES defaults to 2 GB of originals. See [owner access and recovery](docs/SECURITY.md). See [.env.example](.env.example). [Back up](docs/BACKUP_RECOVERY.md) before migrations.

## Verify and develop

Run `uv run playwright install chromium --only-shell` then `uv run pytest -q`. [Testing](docs/TESTING.md) covers Ruff, mypy and optional asset rebuilding with Node 24 and npm. No printer, payment provider or public domain required. After approval and manual confirmation, queue a file to Simulated printer and run `uv run python -m app.printing.worker simulate --once`. The optional Windows adapter uses .NET 10.

Use **Preview and edit** to page through a PDF, extract, reorder, rotate, merge or compress pages, adjust a photo, or place both sides of an ID on A4. Each edit invalidates earlier quotes. Enable local scan correction with `uv sync --locked --extra scan` and run with `uv run --extra scan python -m app`. See [editing and optional converters](docs/EDITING.md).

The **Photo studio** link inside the image editor creates generic photo sheets. Choose framing, dimensions, DPI, spacing and optional guides. Use **Check layout** before exporting. Print the PDF at actual size for measured output. The A4 queue fits to the driver area. See [local model limits](docs/AI_MODELS.md).

See [documentation](docs/README.md), [architecture](docs/ARCHITECTURE.md), [Windows operation](docs/DEPLOYMENT.md), [Cloudflare setup](docs/CLOUDFLARE.md), [troubleshooting](docs/TROUBLESHOOTING.md) and [progress](docs/PROGRESS.md). Report non-sensitive issues through GitHub and vulnerabilities [privately](SECURITY.md). No open-source licence has been granted. This is development software.

## Counter operations

Use **Team** to provision individual logins. See the [role matrix](docs/SECURITY.md). **Reports** reconciles manual payments, counter service sales, expenses and refunds in the shop time zone. Stock changes are manual. The customer portal has Hindi and Bengali guidance and key ordering labels. Opt in to watch for pickup on the tracking page.

Revision 0007 adds holiday dates, copying print settings across files, walk-in discounts and order closure. Before payment, staff can attach one equal-page replacement per file. Original files and quoted prices remain available until retention cleanup. See [counter instructions](docs/OWNER_GUIDE.md).
