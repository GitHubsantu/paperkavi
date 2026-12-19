# Runtime and boundaries

The two local listeners share SQLite and private files. Dashed links show planned boundaries.

```mermaid
flowchart LR
  Mobile -. HTTPS .-> Worker
  Worker -. protected tunnel .-> Customer
  Browser --> Customer[Loopback customer FastAPI]
  Owner --> Admin[Separate owner listener]
  Customer --> DB[(Local SQLite WAL)]
  Admin --> DB
  Customer --> Files[Private local storage]
  DB -- leases --> Jobs[Bounded worker]
  Jobs --> Files
  Jobs -- authenticated local IPC --> Agent[Windows agent]
  Agent -.-> Spooler
```

A single Python application owns domain services. Jinja templates consume server decisions. Tailwind is compiled before startup. Local HTMX refreshes tracking on demand. CSP-compatible Alpine supplies upload feedback. No code from a runtime CDN. Separate processes handle untrusted parsing and slow printing.

Guest upload → validated immutable revision → server quote → transactional order and payment state → owner approval → durable job → dispatch → operator confirms readiness and pickup. Keep payment, processing, fulfillment and printing independent. Store originals, derivatives and temporary work under generated IDs outside web roots. No public object URL.

On storage failure stop writes and report unavailable. On origin failure the edge serves navigation fallback and fails APIs without replay. On uncertain spool or payment result reconcile before retry. No background consumer starts inside web startup. See [ADR 1](adr/0001-local-first.md).

Public HTTPS → route-limited Worker → distinct HTTPS tunnel hostname → named Tunnel → loopback 8002 → customer app and local database. The Worker streams requests, drops spoofable credentials and supplies a private shared header. Origin authentication and browser CSRF checks are independent. See CLOUDFLARE.md.
