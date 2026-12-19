# Dependency register

Exact versions and hashes are in uv.lock and package-lock.json. Initial metadata review follows. Before shipping generate a full SBOM, inspect bundled native libraries, include required notices, review updates and confirm redistribution terms. No licence is granted for PaperKavi.

|Use|Components and declared terms|
|---|---|
|Runtime|Python 3.12 PSF, SQLite public domain, FastAPI, SQLAlchemy, Alembic, Pydantic, pydantic-settings and AnyIO MIT|
|HTTP and views|Uvicorn, Starlette, Jinja2, MarkupSafe BSD-3-Clause, h11 MIT|
|Time zones|tzdata Apache-2.0 with underlying IANA data|
|Styles|Tailwind CSS and CLI MIT, check bundled platform binaries before distribution|
|Development|pytest, mypy and Ruff MIT, HTTPX BSD-3-Clause, Playwright Apache-2.0, Pillow MIT-CMU. Chromium is test-only with separate notices|

Review locked transitive packages including certifi MPL-2.0, greenlet MIT and PSF-2.0, and OS-specific dependencies. Models, PDF engines, converters and printer runtimes require separate review before use.

## Phase 1 additions

Pillow is now a runtime dependency. Installed metadata lists pypdf BSD-3-Clause, python-multipart Apache-2.0 and argon2-cffi MIT. pypdfium2 5.15.2 declares BSD-3-Clause, Apache-2.0 and dependency licences. PDFium is installed from its wheel for development. Include its full LICENSES and BUILD_LICENSES and complete binary redistribution review before packaging. No PDF binary in source control.

Local JavaScript under app/static/js/vendor includes HTMX 2.0.11 (0BSD), Alpine CSP 3.17.6 and Vue reactivity (MIT). Notices accompany the files. npm run bundle refreshes the JS from pinned packages. On Alpine upgrades obtain the matching upstream LICENSE.md and verify all notices.

The Windows adapter targets .NET 10 Windows Desktop, built with Microsoft SDK 10.0.405 and no external NuGet packages. Use a separately installed runtime. Check the Microsoft distribution terms and applicable notices before bundling any runtime or native binary.

The optional scan extra uses OpenCV Python headless 4.14.0.94 (Apache-2.0 metadata with separate third-party notices) and NumPy 2.5.5 (BSD-3-Clause, 0BSD, MIT, Zlib and CC0-1.0 metadata). Review all wheel licences including media codecs before packaging. LibreOffice, Tesseract and trained language data are not distributed with this repository. Verify exact releases, notices and terms before any bundling.

See AI_MODELS.md for OpenCV cascade provenance and licence obligations. They are loaded from the optional installed package only.

QR generation uses qrcode 8.3.1 (BSD-3-Clause). HTTPX is a runtime dependency for server-side sandbox verification. No provider SDK is embedded.

Development tools Wrangler 4.176.0 (MIT OR Apache-2.0) and Miniflare 5.20261216.0 (MIT) are locked via npm. No tunnel binary is shipped.

Generate the Python inventory using uv export --locked --no-dev --extra scan --format cyclonedx1.5 --output-file sbom.json --quiet. The local export produced 38 components. Run npm sbom --sbom-format=cyclonedx --package-lock-only for build tooling (201 components in the local export) and review lockfile licence metadata and notices. No new permission to redistribute third-party binaries is assumed. The source bundle is for private development only.
