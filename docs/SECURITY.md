# Security operations

Run as a dedicated standard user. Restrict data directory ACLs to the service account and administrators, encrypt the volume and lock the workstation. Bind only loopback. The development launcher disables proxy headers and access logging. No reusable owner credentials. Never publish the local listener directly. The foundation exposes only a closed status, static resources and probes.

Before intake require Argon2id, throttled access, opaque rotated sessions, HttpOnly and SameSite cookies, Secure over HTTPS, CSRF and object ownership checks. Disable document logging, use generated storage keys and serve inert attachment downloads. Confirm destructive actions. Review [threats](THREAT_MODEL.md).

On suspected compromise stop ingress, pause dispatch, isolate the machine, preserve minimal audit evidence, revoke sessions, rotate affected credentials, investigate scope and seek qualified advice on notifications. Patch and restore a known clean copy, reconcile uncertain attempts and retest before resuming. Report via [private process](../SECURITY.md).
