# Security operations

Run as a dedicated standard user. Restrict data directory ACLs to the service account and administrators, encrypt the volume and lock the workstation. Bind only loopback. The development launcher disables proxy headers and access logging. No reusable owner credentials. Never publish the local listener directly. Use localhost for the owner and 127.0.0.1 for the customer. Only the owner listener mounts administrative routes. Do not run untrusted local services on either host. Cookies are host scoped, not port scoped.

First setup requires the one-time local setup-code.txt. Argon2id protects the password. The owner listener allows six setup or login posts per minute per process. Login rotates the random cookie. Store only digests, check expiry on access and revoke on logout. Sessions expire after eight hours for owners or one hour for guests. Both use HttpOnly and SameSite Strict. Strict Origin and form CSRF checks protect posts. HTTPS and Secure cookies are required before exposing a public origin. Never share tracking links.

For forgotten passwords stop both processes. As the protected local OS account set the usual data directory and run uv run python -m app.recover in a private interactive terminal. Enter the new password twice and confirm RESET. This invalidates owner sessions and creates an audit event. Restart both apps. Never supply a password in command arguments or bypass OS access controls.

PDF and image validation has time, process and memory limits. The subprocess still has the OS privileges of its caller. Run on synthetic files until hardened.  Disable document logging, use generated storage keys and serve inert attachment downloads. Confirm destructive actions. Review [threats](THREAT_MODEL.md).

On suspected compromise stop ingress, pause dispatch, isolate the machine, preserve minimal audit evidence, revoke sessions, rotate affected credentials, investigate scope and seek qualified advice on notifications. Patch and restore a known clean copy, reconcile uncertain attempts and retest before resuming. Report via [private process](../SECURITY.md).

Office conversion is disabled until configured. File preflight and profile settings do not establish an OS sandbox. Block network access, restrict process permissions and test on a disposable machine before enabling any converter. Treat originals, edited outputs, private preview URLs, extracted text, spool artifacts and exported copies as sensitive.

Webhook handlers use provider-specific signatures and server-side reconciliation. Test transactions cannot authorize dispatch. See PAYMENTS.md for replay, uncertainty and manual confirmation procedures.

The optional tunnel uses an independently configured origin with no admin router. All three listeners disable proxy headers. Protect the entire tunnel path, disable sensitive logs, rotate the shared header and test both hostnames following CLOUDFLARE.md.

## Staff

Use the owner login name owner. Only the owner can create and disable team accounts. Disable a departing staff member immediately. This expires existing sessions. Provision a new login for replacement access. Audit entries record staff identity separately from the owning shop. System activity without a staff ID is grouped with the owner.

|Role|Access|
|---|---|
|All staff|Order status and price|
|Operator|Walk-ins, notes, files, approvals and queue|
|Cashier|Payment confirmation, receipts and pickup|
|Manager|Both roles, refunds, reconciliation, stock, reports and settings|
|Owner|All functions including team administration|

Remove individual grants at creation. Local OS access to the data folder bypasses browser roles. Use separate OS privileges and lock the counter. CSV contains fixed field names and server-produced numbers only.

Before accepting a replacement, verify all pages, original print parameters and customer consent. Never transfer content between customers. Only an authenticated staff member with file permissions can attach an unsubmitted draft in their own session. Replacements reset approval. Payment attempts and jobs block edits. Walk-in discounts require file and refund permissions.
