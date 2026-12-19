# Runtime and boundaries

Only the local storefront, readiness probes, SQLite and migration runner exist at foundation. Dashed links show planned boundaries.

```mermaid
flowchart LR
  Mobile -. HTTPS .-> Worker
  Worker -. protected tunnel .-> Customer
  Browser --> Customer[Loopback customer FastAPI]
  Owner -. local .-> Admin[Separate owner listener]
  Customer --> DB[(Local SQLite WAL)]
  Admin -.-> DB
  Customer -.-> Files[Private local storage]
  DB -. leases .-> Jobs[Bounded worker]
  Jobs -.-> Files
  Jobs -. authenticated local IPC .-> Agent[Windows agent]
  Agent -.-> Spooler
```

A single Python application owns domain services. Jinja templates consume server decisions. Tailwind is compiled before startup. Introduce local HTMX and CSP-compatible Alpine only with interactive features. No code from a runtime CDN. Separate processes handle untrusted parsing and slow printing.

Guest upload → validated immutable revision → server quote → transactional order and payment state → owner approval → durable job → dispatch → operator confirms readiness and pickup. Keep payment, processing, fulfillment and printing independent. Store originals, derivatives and temporary work under generated IDs outside web roots. No public object URL.

On storage failure stop writes and report unavailable. On origin failure the edge serves navigation fallback and fails APIs without replay. On uncertain spool or payment result reconcile before retry. No background consumer starts inside web startup. See [ADR 1](adr/0001-local-first.md).
