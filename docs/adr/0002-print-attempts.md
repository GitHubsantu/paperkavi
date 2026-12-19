# 0002 · Print jobs are separate from web requests

Accepted for Phase 2. Persist a job per accepted line and an attempt per lease. One active lease at a time avoids parallel driver contention on the initial shop PC. Treat the interval after the dispatch commit as uncertain until an acknowledgement arrives. This can require manual intervention on a job that never reached the device, which is preferable to duplicate prints.

Use bounded raster composition for the A4 fit path. It avoids relying on native PDF support and permits local previews and independent N-up accounting. The trade-offs are temporary disk space, raster resolution and the need to qualify printer margins. Exact physical photo sizes and higher-quality paths require separate validation. The native executable is short-lived, Windows-only and launched by the operator worker. Its named pipe is private to the current Windows user. Simulation has no path to a physical spooler.
