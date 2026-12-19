# Recovery procedure for development

Stop all processes using the database. On the local volume run a SQLite integrity check. Use SQLite backup or copy the complete stopped data directory, including any WAL and auxiliary files, to encrypted access-controlled storage. Never copy just a live main file. Record the code revision, migration and timestamp separately. Keep a pre-upgrade snapshot.

Restore into a new isolated local directory with no ingress or job worker. Point PAPERKAVI_DATA_DIR there, verify PRAGMA integrity_check returns ok, PRAGMA foreign_key_check is empty and the expected migration is present. Start the matching code and test readiness and counts. Retain the original until validation. Reconcile external events before resuming future dispatch. Automated backup, retention and restore qualification are Phase 8 gates.
