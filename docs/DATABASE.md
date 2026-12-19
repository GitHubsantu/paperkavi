# Local schema and migration contract

Revision 0001_shop creates shops(id INTEGER PK constrained to 1, name trimmed length 1–80, timezone, closed). All fields required. Empty means setup incomplete. The ORM defaults closed. Alembic owns alembic_version. SQLite foreign keys, WAL and busy timeout are configured on every connection. Files stay outside SQLite.

## Target relationships

```mermaid
erDiagram
  SHOP ||--o{ HOURS : schedules
  SHOP ||--o{ HOLIDAY : overrides
  SHOP ||--o{ USER : employs
  USER ||--o{ SESSION : authenticates
  USER }o--o{ ROLE : holds
  ROLE }o--o{ PERMISSION : grants
  GUEST ||--o{ DRAFT : owns
  DRAFT ||--o{ ASSET : contains
  ASSET ||--|{ REVISION : versions
  REVISION ||--o{ TRANSFORM : applies
  REVISION ||--o{ PROCESSING_JOB : requires
  DRAFT ||--o{ QUOTE : prices
  SERVICE ||--o{ RATE_VERSION : prices
  RATE_VERSION ||--o{ QUOTE_LINE : freezes
  QUOTE ||--|{ QUOTE_LINE : contains
  QUOTE ||--o| ORDER : accepted
  ORDER ||--|{ ITEM : includes
  REVISION ||--o{ ITEM : fixes
  ORDER ||--o{ PAYMENT : attempts
  PAYMENT ||--o{ EVENT : verifies
  PAYMENT ||--o{ REFUND : reverses
  ORDER ||--o{ ADJUSTMENT : records
  ORDER ||--o{ RECEIPT : documents
  ITEM ||--o{ PRINT_JOB : queues
  PRINTER ||--o{ CAPABILITY : supports
  PRINTER ||--o{ PRINT_JOB : routes
  PRINT_JOB ||--o{ ATTEMPT : tracks
  USER ||--o{ AUDIT : performs
  SHOP ||--o{ INVENTORY_MOVEMENT : counts
  SHOP ||--o{ EXPENSE : incurs
  ASSET ||--o{ RETENTION_TASK : expires
  ORDER ||--o{ NOTIFICATION : triggers
```

Plan unique session digests, quote consumption, provider event IDs and job keys. UTC instants, local display. Index state and expiry. Keep nonnegative integer paise, explicit signed adjustments and immutable snapshots. Apply foreign keys and transactionally check ownership, revision, expiry and price at checkout. Use Alembic batch operations for SQLite changes. Review generated SQL and test empty, upgrade and downgrade paths on disposable data. Never edit an applied revision.
