# Payment boundaries

Phase 1 separates manual owner confirmation of cash and shop UPI from approval. Screenshots, customer references and redirects cannot verify funds. Owners must check receipt outside the app and tick the confirmation box before marking a payment. The order references the accepted quote and records the method and a separate manual confirmation with an audit event. No money moves through the app.

In Phase 5 start with mocks then isolated PayU and Razorpay sandbox accounts. Verify signatures on original bytes and provider, merchant, order, currency, amount and terminal status. Persist unique events before acknowledging. Exercise duplicates, invalid signatures, out-of-order events, outages and partial refunds. Reconcile discrepancies before printing. Never collect card data or enable live credentials by default.
