# Backup, recovery and rollback

Use the matching build, a restricted local account, and encrypted local storage. A snapshot contains sensitive documents, password hashes, customer references and the audit ledger. Keep separate, short-lived copies under access control. Do not put these in the repository, cloud sync or a shared directory. Keep the deployment configuration and secret recovery material separately. The snapshot has no built-in encryption or signature. Only restore a trusted snapshot. SHA-256 detects accidental changes, it cannot authenticate the source.

## Make a stopped snapshot

1. Pause new orders and dispatch. Resolve work already sent to printers. Stop tunnel ingress, worker, all app processes and converters. Wait for station shutdown. A database backup alone cannot synchronize external files. Keep the shop stopped throughout the copy.
2. From the installed application root set PAPERKAVI_DATA_DIR to the existing shop location. Choose a new absolute snapshot destination outside both data and application trees. Record the Git SHA, build hash, migration level and time beside the snapshot.
3. Run the commands below with example paths replaced.

~~~powershell
$env:PAPERKAVI_DATA_DIR = 'D:\Shop\Private'
.\station.cmd check
.\.venv\Scripts\python.exe -m app.maintenance backup 'D:\Protected\BeforeUpdate'
~~~

The tool performs SQLite integrity and foreign key checks, uses the SQLite backup API, checks document presence, copies the recognized documents and print trees, verifies file digests and writes manifest.json last. No setup file, .env, logs or operating system print spool are included. A failed operation may leave partial output. Quarantine it and retry into a fresh destination.

## Restore drill

~~~powershell
$env:PAPERKAVI_DATA_DIR = 'D:\Shop\RestoredTest'
.\.venv\Scripts\python.exe -m app.maintenance restore 'D:\Protected\BeforeUpdate'
.\station.cmd check
~~~

The destination must not exist. Use the original code revision for restoration. The tool checks the manifest and refuses conflicting paths or a mismatched migration. Sessions expire, shop and dispatch pause, queued and preparing jobs become cancelled, and dispatching jobs become uncertain. Keep ingress and the worker off. Check order, inventory, receipt, audit and refund totals and open a synthetic preview. Reconcile physical output, provider records and newer counter transactions before reauthorizing any work. Tracking links can still be valid until expiry. Starting the station resumes retention, including expired drafts.

## Update and rollback

Keep the old application intact. After a successful backup and restore rehearsal, install the reviewed new build in a separate directory using a restored copy of the database. Run the migration and integrity checks, start the new local listeners and verify health. Check settings and run a synthetic order through simulation before allowing traffic. Ensure that only one worker uses the selected data directory.

On failure stop all processes and use the old build with a fresh restore of its matched snapshot. Retain the failed data separately until all intervening payments, order changes and dispatches are reconciled. Avoid live downgrades. Never run old and new stations simultaneously. Review encrypted backup expiry after every restore. File deletion in the shop cannot delete a prior backup or an exported copy.
