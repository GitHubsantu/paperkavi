# Printing and qualification

The default device is a simulation. No print worker starts in HTTP processes. No automatic physical printing. Use synthetic files only.

## Safe exercise

1. Upgrade through revision 0003. Create a local order, approve it and manually confirm the synthetic payment in the owner view.
2. Select **Simulated printer** for a file, check the settings and queue it. Confirm its state under Printers.
3. Run `uv run python -m app.printing.worker simulate --once`. Without --once the simulation worker checks for work every three seconds when idle. Stop with Ctrl+C.
4. Refresh the order. Simulated means a print artifact was prepared and verified. It never sets physical readiness.

Pages accept all, odd, even or comma-separated unique pages and ascending ranges in the requested order. Copies are collated. Group selected pages into 1, 2, 4, 6, 9 or 16 per side. Charge only occupied sides at the chosen service rate. Calculate duplex sheets by rounding each copy up separately. For five pages, two per side, two duplex copies, charge six sides on four sheets. The extra back at each boundary is blank.

The renderer fits content into an A4 portrait raster at 1240 × 1754 pixels (about 150 dpi), holding one side at a time. The isolated subprocess writes numbered PNGs under print/{random-attempt}. The saved manifest contains hashes of the files, duplex, copies and colour. Reuse requires digest verification. A single job corresponds to one quote line. The worker commits its lease before preparing. Expired preparation leases can be reclaimed, at most three attempts. Expired dispatch leases and lost acknowledgements become uncertain. Confirm the physical result before choosing retry or ready. Cancellation and reassignment are restricted to jobs before dispatch or failed preparation. No blind retry of a submitted job.

## Native Windows path

Build with .NET 10 SDK x64 from the project root.

```powershell
dotnet build printer-agent/tests -c Release
dotnet run --no-build --project printer-agent/tests -c Release
uv run python -m app.printing.worker ping
```

Ping only opens an authenticated, one-use current-user named pipe. The parent provides a fresh secret over inherited stdin. The agent accepts a length-limited JSON message and resolves artifacts below the local data directory. No public IPC routes. The source and build output directories must be writable only by trusted operators.

Device qualification is pending. With a test workstation and approval, use the worker's discover mode to refresh installed printer capabilities. Discovery alone cannot establish online status. It reports available paper, trays, resolutions and printable area. The order UI filters for A4, colour and duplex compatibility. Do not enable a virtual file printer. Confirm the driver uses the intended tray, one page per side, one copy, no booklet or automatic scaling. These private driver settings cannot all be interrogated. Requires a separate interactive invocation of dispatch mode and confirmation for one real job. Never use this mode without explicit authorization.

The native adapter rechecks the device, fixes A4 portrait, colour and supported duplex, renders the prepared sides via Windows GDI and records the StartDoc job identifier. Copies and padding are expanded only by the agent. StartDoc and EndDoc indicate spool submission. Inspect paper and the Windows queue separately. No reliable live jam, toner or completion telemetry yet.

Record OS, printer model and driver version. Use synthetic numbered pages to check margins, scale, colour, both binding edges, N-up, blank backs, copy boundaries, jam, offline device, cancellation and restart around dispatch. Compare the saved artifact with output and journal. Verify no duplicate. Do not qualify a device until this passes.

During an emergency check Pause new print dispatches in Settings. Claimed jobs can finish. Stop the physical device or manage its Windows queue as appropriate. Confirm pickup only after every job has been marked ready and full payment is recorded. Simulations cannot satisfy pickup.
