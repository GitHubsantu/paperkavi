# Install a local Windows station

This is an unsigned development bundle. Use synthetic documents and a supported Windows x64 installation. No administrator privileges, public firewall ports or system services are needed for local ordering.

## Prepare the bundle

In a reviewed checkout install [uv](https://docs.astral.sh/uv/) and Python 3.12. The tested uv version is 0.14.0. Run uv sync --locked and uv run python scripts/package.py. The command packages reviewed tracked runtime files, compiled assets, migrations, documentation and optional printer source into dist/PaperKavi-windows.zip and prints its SHA-256. Rebuild only from a clean checkout. Verify provenance independently. Do not distribute until licensing and release approval. No Python, .NET, office suite, tunnel, AI model or browser binary is bundled.

Extract into a new, trusted local folder. Use a dedicated standard Windows account and a private, encrypted data volume. Restrict both locations to this account and administrators. Keep all paths outside synchronized and network folders. Use the same account for installation, launch and maintenance. The uv executable must be on PATH. A first installation normally requires network access to retrieve locked packages and Python. An offline installation requires a populated cache.

## Install and run

Set process variables via the operator's secure environment. The example file is documentation only. Default data is %LOCALAPPDATA%\PaperKavi. Override PAPERKAVI_DATA_DIR with an absolute path outside the software directory, identical in every shell. Set PAPERKAVI_TIMEZONE before setup. Back up before updating an existing shop. Run these commands from the extracted folder.

~~~powershell
.\station.cmd install
.\station.cmd start
~~~

Use install scan instead of install for the optional OpenCV packages. Installation uses [locked sync without the development group](https://docs.astral.sh/uv/concepts/projects/sync/) and explicit Alembic migrations. Keep this copy separate from a development environment. The foreground process starts only the two local listeners and hourly retention. It never starts a print worker or tunnel. In a second shell run the following individually as needed.

~~~powershell
.\station.cmd health
.\station.cmd check
.\station.cmd stop
~~~

Health checks both HTTP readiness endpoints. Check inspects the database and private file layout. Stop requests graceful shutdown through a private file. Wait for exit before copying data. Ctrl+C in the start console also requests exit. station.log contains lifecycle and retention counts only, rotated at 256,000 bytes with three prior files.

Open [setup](http://localhost:8001/) and follow the [owner guide](OWNER_GUIDE.md). Use [the local storefront](http://127.0.0.1:8000/). Readiness can be healthy when the shop is closed. For automatic startup use Task Scheduler, at logon of the dedicated user, no elevation. Set the program to the installed .venv\Scripts\python.exe, arguments to -m app.station start and working directory to the installed root. Set the same protected environment and prevent concurrent instances. Disable the task before maintenance. Startup registration is a manual operator action.

For development the two separate python -m app and python -m app owner commands remain available. They omit scheduled cleanup. Follow [backup and rollback](BACKUP_RECOVERY.md), [optional printing](PRINTING.md) and [authorized edge setup](CLOUDFLARE.md). To uninstall, stop the station, remove its startup task and preserve the data and snapshots separately before retiring the software directory. No reset command silently erases shop data.
