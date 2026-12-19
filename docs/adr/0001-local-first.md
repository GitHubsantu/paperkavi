# 0001 · Single workstation and explicit migrations

Accepted for foundation, 2026-12-19. A shop needs internet-independent operation. Use FastAPI factories, SQLAlchemy and file-backed SQLite WAL on one local disk. One writer at a time limits throughput. Keep transactions short, enforce foreign keys per connection and allow five seconds for lock contention. Run Alembic explicitly after a verified backup. Readiness checks the expected revision and shop table, independently of opening status.

Use a per-user data directory until the installer can provision a restricted service directory. No elevated runtime. The operator manages disk ACLs and local volume selection. No shared drive. A closed storefront before setup prevents unintended intake. A distinct admin listener avoids authorizing requests from tunnel headers. Revisit concurrency and branch partitioning only after measuring workload.
