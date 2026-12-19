# Local schema and migration contract

Revision 0001_shop creates shops(id INTEGER PK constrained to 1, name trimmed length 1–80, timezone, closed). All fields required. Empty means setup incomplete. The ORM defaults closed. Alembic owns alembic_version. SQLite foreign keys, WAL and busy timeout are configured on every connection. Files stay outside SQLite.

Revision 0002 extends shop hours, pickup instructions, pause, manual UPI and price version. Owners are keyed by shop. Sessions reference owners or represent guests. Revisions with submitted=false form the holder's cart. Documents are keyed by random ID. Creation order uses UTC epoch nanoseconds. Other instants use UTC epoch seconds. A quote holds a snapshot of service rates and page counts in quote_lines. Accepted quotes are unique per order and lines serve as immutable order items. Approval and payment have separate flags. Audit records reference the operator. Writes use BEGIN IMMEDIATE to serialize checkout and rate changes. Downgrade removes the new tables and data. Use only on disposable databases.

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

Revision 0003 adds selection, nup and duplex to quote_lines. Pages counts selected logical pages. The line subtotal is rate times copies times occupied sides per copy. Printers stores capability snapshots and a seeded fake device. Print_jobs has a unique line foreign key, printer reference, constrained state, priority, lease, attempt count and immutable artifact manifest. Print_attempts uses unique (job_id, number), a random attempt key, result and spool reference. See adr/0002-print-attempts.md.

Revision 0004 adds archived, sources and transformation to revisions. An edit archives its input rows and creates a generated revision with bounded parent IDs and operation data. Only active items enter a quote. An edit or undo invalidates unaccepted quotes atomically. Undo removes the unused child and reactivates direct inputs. Checkout locks the full ancestry against editing. Owner downloads of the accepted version and prior inputs are separately audited.

Revision 0005 adds Payment per order, append-only PaymentEvent records, uniquely keyed manual Refund adjustments and a Receipt per settled payment. Backfill uses confirmed orders and their frozen quotes. Reconcile on provider identity before accepting a transition. Refunds affect retained revenue separately from gross payment.

Revision 0006 adds staff accounts, optional staff attribution to sessions and audit, shop contact, dispatch pause and retention preferences, collection timestamp and private order note. Entries record idempotent cash services, costs in paise or stock changes in units. Supplies hold manual quantities and thresholds. No stock is automatically deducted.

A collected order keeps quote lines and revision identifiers for accounting. A zero revision size denotes a purged file. Hourly cleanup excludes jobs that have not reached ready. Restore expires sessions, pauses intake and dispatch, cancels unclaimed or preparing jobs and marks dispatching jobs uncertain for manual reconciliation.

Revision 0007 stores holiday dates, discount paise on the immutable quote, closure reason and UTC resolution time, and a replacement mapping with one unique submitted revision per order line. The quoted line always references the original. Workers resolve the mapping when preparing output. Downgrade refuses to discard populated new fields. Restore a paired snapshot instead.
