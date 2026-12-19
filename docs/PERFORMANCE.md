# Performance budget

Foundation assets are local. The compiled CSS measured 8,445 bytes on Windows at Phase 0. The status page uses two SVG images and no JavaScript. No polling or models. No device throughput claims.

Benchmark synthetic 1/10/100 page inputs, mixed carts at 1/5/10 concurrent sessions, preview and quote latency percentiles, peak conversion working set, disk usage and restart reconciliation. Record CPU, RAM, OS, revision and warm/cold runs. Validate the provisional 4 GB basic and 8–16 GB AI targets before release.

The Phase 2 renderer reserves 100 MB headroom plus 7 MB per occupied side of one copy before rendering. N-up is baked into each side. Copies reuse the same files. Job preparation timeout is 90 seconds, with a 180 second preparation lease and a 300 second dispatch lease. Large jobs can exceed these limits. Measure before raising them.

## Windows synthetic run, 2026-12-19

Ran python -m scripts.benchmark with CPython 3.12.16 on Windows 11 build 26300, Ryzen 5 3550H, 19,263,008,768 bytes installed memory reported by Windows. HTTPX used in-process ASGI on a new temporary SQLite shop. Each session uploaded one synthetic blank A4 PDF sequentially through the real parser before concurrent pricing and order submission. This separates the single-parser limit from database concurrency. No browser, WAN, gateway or printer latency is included.

|Sessions|Pages per file|Upload through preview median / max ms|Quote median / max ms|Concurrent quote and submit batch ms|
|---|---|---|---|---|
|1|1|440.69 / 440.69|28.71 / 28.71|44.27|
|5|10|402.58 / 419.32|49.96 / 108.62|157.84|
|10|100|425.11 / 431.31|154.20 / 337.50|349.46|

Home HTML plus compiled CSS and logo measured 15,492 uncompressed bytes. The 16 orders used 431,228 bytes on disk after closing the database. Expired preparation recovery took 5.88 ms. A separate scripts.benchmark --conversion run with the base interpreter and installed packages peaked at 198,619,136 bytes of working set sampled via PowerShell every 15 ms. This includes Python imports, a generated 2480 × 3508 white PNG and its PDF export. The virtual environment launcher has its own process and was excluded.

These are single runs, unsuitable for capacity guarantees. Blank pages compress unusually well. Repeat with scanned and mixed-content documents and constrained hardware before endorsing a 4 GB machine.
