# Payment boundaries

No transactions in foundation. Phase 1 separates manual owner confirmation of cash and shop UPI from approval. Screenshots, customer references and redirects cannot verify funds. Keep paise, quote revision, method and a minimal audit event.

In Phase 5 start with mocks then isolated PayU and Razorpay sandbox accounts. Verify signatures on original bytes and provider, merchant, order, currency, amount and terminal status. Persist unique events before acknowledging. Exercise duplicates, invalid signatures, out-of-order events, outages and partial refunds. Reconcile discrepancies before printing. Never collect card data or enable live credentials by default.
