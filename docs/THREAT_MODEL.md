# Threat model

Assume hostile websites, customers, files, proxy metadata and callbacks. Trust only a patched workstation and restricted data account. A compromised local administrator can read or change local state.

|Boundary and abuse|Current control|Further checks|
|---|---|---|
|DNS rebinding and cross-origin forms|Loopback, allowed hosts, no proxy trust, restrictive CSP|Distinct owner origin, CSRF and Origin checks, authenticated role and object authorization|
|Private documents or tracking URLs leaked|No access logs, external DB and no-store|Opaque IDs, digested tokens, path containment, expiry, download audit, no private analytics|
|Parser exploit or resource exhaustion|Per-file child with memory and time caps, one checker per app|Stream quotas, type validation, page and pixel limits, restricted subprocess, timeout, cleanup|
|Forged payment or stale quote|Frozen pricing, manual confirmation only|Immutable prices, raw signature, exact amount/order checks and unique events|
|Duplicate print or arbitrary file request|Separate worker, attempt journal, authenticated one-use pipe and manual output confirmation|Authenticated manifests, lease, attempt journal and operator reconciliation|
|Tunnel bypass or offline replay|Loopback only|Origin authentication, route allowlist and no retry of mutations|
|Disk loss or theft|Protected data directory required|Encrypted offline backup and tested restoration|

Retest denial paths before enabling any new boundary. Record newly discovered risks in KNOWN_ISSUES.
