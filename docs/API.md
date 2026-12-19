# HTTP and IPC contracts

Implemented on 127.0.0.1 port 8000. Use 127.0.0.1 for customers and localhost on port 8001 for owners. No auth needed for these reads. No proxy headers or public schema UI.

|Method and path|Result|
|---|---|
|GET /|200 storefront or closed shop, or 503 when storage is unavailable|
|GET /health/live|200 {"status":"alive"}|
|GET /health/ready|200 {"status":"ready"} with current migration and shop table, otherwise 503 {"status":"unavailable"}|
|GET /static/{path}|Packaged assets only, 404 for missing resources|

## Order contracts and future endpoints

Use HTML GET and form POST with redirects for ordinary browser actions. Require session-bound CSRF on writes, scoped object lookup on reads, no-store private responses. Version JSON under /api/v1. Quote and checkout reject extra fields. Missing access to a specific object returns 404. Planned JSON errors such as {"error":"stale_quote"} use 409 for conflicts, 413 for limits, 422 for validation, 429 for throttling and 503 for outages. Never echo sensitive data.

|Listener and access|Method and path|Request → response|
|---|---|---|
|Customer, public|GET /api/v1/shop|availability, hours and enabled services|
|Customer, new guest|GET /order|session cookie, form and CSRF|
|Customer, guest|POST /uploads|multipart file ≤50 MB, aggregate ≤100 MB → private revision, page count|
|Customer, guest|GET /preview/{revision}|first-page raster thumbnail|
|Planned Customer, guest|POST /processing|revision and normalized operations → job ID|
|Planned Customer, guest|GET /processing/{job}|state and progress|
|Customer, guest|POST /quote|revision IDs, service and copies → quote, breakdown in paise, expiry|
|Customer, guest|POST /orders|quote ID and payment choice → private tracking access|
|Customer, scoped token|GET /track/{token}|status, pickup code and truthful payment state|
|Customer, order holder|POST /orders/{order}/payments|provider → checkout attempt|
|Owner, local first run|GET and POST /setup|one-time account and settings|
|Owner, local|GET and POST /login, POST /logout|rotate or revoke cookie|
|Owner, authenticated|GET /admin, GET /admin/orders/{order}|dashboard and detail|
|Owner, authenticated|POST /admin/orders/{order}/approve, POST /admin/orders/{order}/confirm-payment|audited state transition|
|Owner, authenticated|GET /admin/download/{revision}|audited attachment|
|Owner, authenticated|GET /admin/walk-in, POST /admin/settings|validated form → updated view|
|Planned Owner, authorized|POST /admin/orders/{order}/replace|new revision|
|Provider, signed|POST /api/v1/webhooks/{provider}|raw signed event → durable acknowledgement|
|Agent, authenticated IPC only|ping, list, submit|health, capabilities or spool job ID|

Phase 5 local checkout is disabled unless explicitly configured. A customer may start one sandbox attempt with POST /orders/{order}/payments using the original guest session, scoped tracking secret and CSRF. GET /track/{token}/qr shows a manually configured UPI QR. POST /api/v1/webhooks/{provider} accepts signed gateway events only, limited to 64 KiB. POST /admin/payments/{id}/reconcile checks provider state. POST /admin/payments/{id}/refund records an already completed manual refund, with owner confirmation and a unique request key. GET /admin/receipts/{id} shows a printable statement.

Phase 4 uses GET /studio/{key} for the current guest or owner draft image and CSRF-protected POST /studio/{key} for layout calculation, local framing suggestions or rendering a new PDF revision. The studio accepts only generic size and crop parameters. No URL or arbitrary model path is accepted.

Phase 3 draft routes on each listener require the current session. GET /edit/{key} shows the private editor, GET /pages/{key}/{number} renders a bounded raster, GET /previous/{key}/{parent} shows a direct input thumbnail, POST /edit/{key} creates an edited revision with validated options, POST /undo/{key} restores its inputs, POST /ocr/{key} runs configured local OCR, GET /export/{key} downloads the current draft as an attachment. POST /uploads may include approved OOXML inputs only when a local converter is configured. GET /admin/source/{key} downloads an original Office upload after submission and records access. No route accepts a filesystem path. Edits invalidate existing quotes.

Phase 2 owner routes use the same local authorization and CSRF policy. GET /admin/printers lists devices and recent jobs. POST /admin/queue/{order}/{line_id} requires printer and confirm=yes. POST /admin/jobs/{job}/{task} supports cancel, retry, priority, reassign or ready with confirm=yes. Reassign also requires printer. No HTTP endpoint directly invokes the adapter. Per-file quote fields range_{revision}, nup_{revision} and duplex_{revision} default to all, 1 and single. Allowed duplex values are single, long and short.

Phase 1 uses an owner listener on localhost port 8001 and a customer listener on 127.0.0.1 port 8000. The owner uses the same upload, preview, quote and checkout paths on the private listener for walk-ins. Both accept POST /remove to discard one draft. GET /admin/settings and POST /admin/settings manage combined rates, hours and payment preferences. GET /admin/preview/{revision} is owner-only. Payment confirmation is manual. All writes require same-origin and a session-bound form token. First setup also requires a private local code.

Example pricing request fields are service_{revision}=mono, copies_{revision}=2 and csrf. Checkout requires quote, method (cash or upi) and csrf. A 3-page document at 200 paise per single-sided print costs 1200 paise before adjustments. Never accept money or page counts from the client.

The optional origin on 127.0.0.1 port 8002 requires a configured Host and X-PK-Origin on every request and exact public HTTPS Origin for form writes. The Worker allows customer routes only. Tunnel failures yield navigation or JSON 503 with Retry-After. See CLOUDFLARE.md.

The owner listener now serves GET and POST /admin/team, GET /admin/reports and /admin/reports.csv with period=today, week or month, POST /admin/entries, POST /admin/note/{id} and POST /admin/orders/{id}/collect. The dashboard accepts a pickup code prefix. Every mutation requires a session and CSRF token. Collection requires explicit confirmation and all lines ready.

POST /admin/orders/{order}/replace/{line_id} takes revision from the current staff member’s open cart, confirm=yes and CSRF. POST /admin/orders/{order}/{task} also accepts reject, correct or cancel with confirmation. All require work permission. Each closure is terminal and excludes the order from payment and outstanding totals. Optional discount on POST /quote is whole paise and needs both work and refund rights on a walk-in. Customer discount attempts return 403.
