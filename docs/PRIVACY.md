# Data handling

Local development stores uploads in documents/{random-id}/original with a JPEG preview and metadata in SQLite. Temporary multipart spools may use OS temp space. File names are discarded. Guest access expires in one hour and tracking links in seven days. Removal of an unsubmitted item requests deletion of its folder. Scheduled cleanup is available with the packaged station. Use a disposable data directory and synthetic files. Owner downloads are separate copies. Future public intake requires the protected edge. Keep original, derived and preview files local. Avoid names, contact and identity details unless operationally necessary and consented to. No external inference or cloud backups.

Guest drafts expire with their one-hour session and owner drafts with their eight-hour session. Collected file retention defaults to 48 hours and is configurable from 1 to 168 hours. Protect pending work and separate business records. Include temporary files, exports, owner downloads and backup rotation in the deletion procedure. Filesystem deletion cannot guarantee physical erasure. Before launch verify authorized export and deletion, and obtain legal review of notices, consent, record retention and applicable Indian privacy and tax requirements.

Edits retain original sources and intermediate versions. Undo deletes the unused child folder when possible. Draft removal includes its lineage. OCR output is returned as escaped text and not persisted by the application. OS temporary files and interrupted jobs can leave remnants requiring review.

Photo suggestions use local detection only after explicit action. No identity matching or outbound transmission. Only the selected layout, crop and processing options are saved with the revision. Do not use real customer photographs during development.

Payment records and receipts contain order and provider references. Treat them as private business records. Never export gateway payloads. Sandbox verification contacts the selected provider only when enabled. Use synthetic buyer contact data.

Internal notes and counter descriptions must not contain customer details. The watch button enables status refresh only on the active page with a bounded interval. No external notification service is connected.

## Retention and review

The packaged station runs the first cleanup shortly after startup and hourly thereafter. Each pass considers up to 100 expired draft revisions and 50 collected orders with all jobs ready. It removes recognized source, history, preview and print files, clears internal order notes and preserves necessary accounting rows. Paused, uncertain, uncollected and simulated jobs can hold files indefinitely. Review those cases manually. For a separate development process run python -m app.maintenance cleanup for a count, then add --apply only after reviewing the policy. Check station.log for failures. Inspect unexpected files under restricted access and rerun cleanup after resolving any error. Database rollback cannot restore deleted files.

## Draft shop notice for legal review

We use the documents you provide to prepare your print order. We process files on the shop PC. Online orders also pass through our network provider. Payment providers receive the data needed to verify selected payments. Ask the counter for the configured collection window, retained transaction information, backup schedule and contact for access or correction requests. Do not upload content you lack permission to print.

Before use, supply the actual shop contact and approved terms, review applicable law, disclose optional processing and obtain necessary consent. Verify the requester before providing records. Export only their authorized materials in a private session, remove temporary copies, review uncollected work and document any accounting or backup retention exceptions. No self-service privacy export or compliance certification is included.

Orders closed without printing use the same retention interval measured from their cancellation, rejection or correction request. Cleanup includes the replacement file and its input history. The customer tracking link records closure without exposing internal notes.
