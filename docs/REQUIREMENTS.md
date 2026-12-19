# Product requirements

PaperKavi gives an Indian print shop a local Windows workstation for orders and a mobile storefront reachable by QR. During internet outages the owner must retain local access. No cloud document store, mandatory GPU, separate database server, external AI, Docker or Redis. Target Windows 10/11 x64 on supported releases. One shop, INR integer paise and configurable Asia/Kolkata display time. The name and tagline are provisional.

## Acceptance trace

|Priority and users|Observable outcome|Phase and verification|
|---|---|---|
|Essential, operator|Start locally, isolate private state, detect missing migrations, use original identity|0, integration and browser suite|
|Essential, guest|See only enabled services, choose PDF/JPEG/PNG/WebP, inspect thumbnails, mix items and copies, see expiring server price, choose cash/manual UPI and privately track without registration|1, order E2E, stale quotes, malicious media and cross-session tests|
|Essential, owner|Set shop, password, services, price, hours and payment policy locally. Review, download and approve orders and enter walk-ins|1, CSRF, authentication and audit tests|
|Essential, operator|Select supported paper, sides, range, N-up, scaling, tray, quality and copies. Preview matches immutable job. Recover safely after failure|2, plan boundaries, fake lifecycle and device qualification|
|Core, customer and owner|Preserve originals across edits, reorder, PDF output, camera scan, ID layout, Office preview and OCR. Permit replacement with confirmation|3, hostile parser and geometry tests|
|Optional enhancements|Photo sizing, manual crop and cutting guides work without AI. Optional local inference preserves identity|4, synthetic faces, low confidence and mm/DPI tests|
|Core, cashier|Provider-independent payment, verification, adjustment, refund and receipt history|5, sandbox event and reconciliation tests|
|Core, remote guest|Stable URL, honest availability, safe API failures, no private routes|6, Worker simulation and separately authorized domain tests|
|Core, staff|Roles, stock, expenses, exports, pickup, reports, accessible English/Hindi/Bengali and opt-in alerts|7, authorization matrix, reconciliation and responsive browser tests|
|Release gate|Install, restore and roll back safely on affordable PCs|8, benchmarks, security regressions and operator guides|

All phases retain least privilege, bounded processing and truthful states. Contact is optional with consent. Never certify government photos, alter official details, or promise tax or privacy compliance. Optional HEIC, PWA, GPU, LAN and offline webhook inbox require separate compatibility and risk review. Hide unsupported options.
