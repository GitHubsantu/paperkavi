# HTTP and IPC contracts

Implemented on 127.0.0.1 port 8000. Accept Host localhost or 127.0.0.1. No auth needed for these reads. No proxy headers or public schema UI.

|Method and path|Result|
|---|---|
|GET /|200 closed shop, or 503 when storage is unavailable|
|GET /health/live|200 {"status":"alive"}|
|GET /health/ready|200 {"status":"ready"} with current migration and shop table, otherwise 503 {"status":"unavailable"}|
|GET /static/{path}|Packaged brand and compiled styles only, 404 for missing resources|

## Planned contracts before implementation

Use HTML GET and form POST with redirects for ordinary browser actions. Require session-bound CSRF on writes, scoped object lookup on reads, no-store private responses. Version JSON under /api/v1. Reject extra fields, return generic 404 for inaccessible objects. JSON errors such as {"error":"stale_quote"} use 409 for conflicts, 413 for limits, 422 for validation, 429 for throttling and 503 for outages. Never echo sensitive data.

|Listener and access|Method and path|Request → response|
|---|---|---|
|Customer, public|GET /api/v1/shop|availability, hours and enabled services|
|Customer, new guest|GET /order|session cookie, form and CSRF|
|Customer, guest|POST /uploads|multipart file ≤50 MB, aggregate ≤100 MB → private revision, page count|
|Customer, guest|GET /preview/{revision}/{page}|raster thumbnail|
|Customer, guest|POST /processing|revision and normalized operations → job ID|
|Customer, guest|GET /processing/{job}|state and progress|
|Customer, guest|POST /quote|revision IDs, service and copies → quote, breakdown in paise, expiry|
|Customer, guest|POST /orders|quote ID and payment choice → receipt and private tracking access|
|Customer, scoped token|GET /track/{token}|status, pickup code and truthful payment state|
|Customer, order holder|POST /orders/{order}/payments|provider → checkout attempt|
|Owner, local first run|GET and POST /setup|one-time account and settings|
|Owner, local|GET and POST /login, POST /logout|rotate or revoke cookie|
|Owner, authenticated|GET /admin, GET /admin/orders/{order}|dashboard and detail|
|Owner, authenticated|POST /admin/orders/{order}/approve, POST /admin/orders/{order}/confirm-payment|audited state transition|
|Owner, authenticated|GET /admin/download/{revision}|audited attachment|
|Owner, authenticated|POST /admin/walk-in, POST /admin/settings, POST /admin/rates|validated form → updated view|
|Owner, authorized|GET /admin/printers, GET /admin/reports, POST /admin/jobs/{job}/retry, POST /admin/orders/{order}/replace|capabilities, summaries, controlled retry, new revision|
|Edge, signed|POST /api/v1/webhooks/{provider}|raw signed event → durable acknowledgement|
|Agent, authenticated IPC only|ListPrinters, Submit, Query, Cancel|typed manifest or attempt ID → capabilities or spool observation|

Example pricing request fields are revision=opaque-id, copies=2. A 3-page document at 200 paise per single-sided print costs 1200 paise before adjustments. Never accept money or page counts from the client.
