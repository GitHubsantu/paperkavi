# Threat model

Assume hostile websites, customers, files, proxy metadata and callbacks. Trust only a patched workstation and restricted data account. A compromised local administrator can read or change local state.

|Boundary and abuse|Foundation control|Gate before enabling the feature|
|---|---|---|
|DNS rebinding and cross-origin forms|Loopback, allowed hosts, no proxy trust, restrictive CSP|Distinct owner origin, CSRF and Origin checks, authenticated role and object authorization|
|Private documents or tracking URLs leaked|No uploads or access logs, external DB and no-store|Opaque IDs, digested tokens, path containment, expiry, download audit, no private analytics|
|Parser exploit or resource exhaustion|No parsers on public inputs|Stream quotas, type validation, page and pixel limits, restricted subprocess, timeout, cleanup|
|Forged payment or stale quote|Checkout disabled|Immutable prices, raw signature, exact amount/order checks and unique events|
|Duplicate print or arbitrary file request|No dispatch interface|Authenticated manifests, lease, attempt journal and operator reconciliation|
|Tunnel bypass or offline replay|No public listener|Origin authentication, route allowlist and no retry of mutations|
|Disk loss or theft|Protected data directory required|Encrypted offline backup and tested restoration|

Retest denial paths before enabling any new boundary. Record newly discovered risks in KNOWN_ISSUES.
