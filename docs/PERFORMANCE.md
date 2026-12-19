# Performance budget

Foundation assets are local. The compiled CSS measured 8,445 bytes on Windows at Phase 0. The status page uses two SVG images and no JavaScript. No polling or models. No device throughput claims.

Benchmark synthetic 1/10/100 page inputs, mixed carts at 1/5/10 concurrent sessions, preview and quote latency percentiles, peak conversion working set, disk usage and restart reconciliation. Record CPU, RAM, OS, revision and warm/cold runs. Validate the provisional 4 GB basic and 8–16 GB AI targets before release.

The Phase 2 renderer reserves 100 MB headroom plus 7 MB per occupied side of one copy before rendering. N-up is baked into each side. Copies reuse the same files. Job preparation timeout is 90 seconds, with a 180 second preparation lease and a 300 second dispatch lease. Large jobs can exceed these limits. Measure before raising them.
