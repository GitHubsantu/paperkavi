# Edge design · Phase 6

No deployment exists. Keep the local service independent. After authorization provision separate public and protected origin hostnames, named tunnel to customer loopback only, authenticated origin and terminal deny rule. Route the public hostname to a module Worker. Stream content, restrict hosts, sizes and rates, remove untrusted headers. Keep secrets outside Git.

Simulate normal navigation, manual closure, tunnel loss, application crash and recovery. On transport failure keep the URL, serve branded offline navigation or API 503 with Retry-After. Never replay uploads or cache private data. Test owner and agent route denial through both hostnames. D1 may hold minimal verified events only after separate configuration. Verify plan limits and current provider instructions before provisioning.
