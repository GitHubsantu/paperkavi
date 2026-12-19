# Payments and reconciliation

The normal counter methods are cash and shop UPI. Payment providers default off. No live gateway mode is implemented. Do not enter production credentials. No payment card data belongs in PaperKavi.

## Counter

1. Check the exact order, amount and method. Accept cash or verify UPI credit independently in the shop account. Never rely on a screenshot, entered reference or customer redirect.
2. Tick the receipt confirmation and choose **Confirm payment**. This creates a manual ledger entry and printable shop record. Approval is separate.
3. The optional PAPERKAVI_UPI_ADDRESS process variable enables a local amount-prefilled QR for orders that chose UPI when enabled in settings. A QR can cause a real transfer. Leave unset during development. It never updates payment state.
4. For a completed counter refund, first stop or resolve any outstanding attempts, return funds outside the app, then record the amount in paise. Confirmation is required. An idempotency key prevents repeated submissions. The receipt shows gross, refunded and retained amounts. Partial and full refunds block additional dispatch. Never change a paid quote in place. No provider refunds can be issued from this build.

## Sandbox only

Use a disposable external data directory and test merchant accounts. Supply matching process variables to both local listeners. Set PAPERKAVI_SANDBOX=true only for authorized sandbox tests. Missing settings hide the corresponding provider. Never paste credentials into docs or the example file.

- Razorpay requires PAPERKAVI_RAZOR_KEY with the test prefix, PAPERKAVI_RAZOR_SECRET, PAPERKAVI_RAZOR_ACCOUNT and PAPERKAVI_RAZOR_WEBHOOK. In test mode subscribe to payment_link.paid at the approved HTTPS origin under /api/v1/webhooks/razorpay. The server creates a [standard test payment link](https://razorpay.com/docs/api/payments/payment-links/create-standard/) with an INR amount in paise and a unique attempt reference. Validate [the signature of the original body](https://razorpay.com/docs/webhooks/validate-test/) before reading it. Match account, order and capture against the [retrieved link](https://razorpay.com/docs/api/payments/payment-links/fetch-id-standard/).
- PayU requires PAPERKAVI_PAYU_KEY, PAPERKAVI_PAYU_SALT, PAPERKAVI_PAYU_TEST_EMAIL and PAPERKAVI_PAYU_TEST_PHONE for synthetic test data. PAPERKAVI_PAYU_RETURN must point to the authorized HTTPS host at /api/v1/webhooks/payu. Configure [test hosted checkout](https://docs.payu.in/docs/payu-hosted-checkout-build-integration) and the webhook for that path. The app uses the sandbox POST target, the basic [request and response hash format](https://docs.payu.in/docs/hashing-request-and-response) and [server verification](https://docs.payu.in/reference/verify_payment_api). Additional charges and split transactions are unsupported. Return pages report the verification result as JSON.

Start a test from the original guest session on the tracking page. A separate attempt is committed before checkout, bound to the frozen quote. The app never sends customer documents, names or photos to a provider. One sandbox attempt per order avoids conflicting manual collection. A test success cannot authorize printing, contribute to counter income or trigger a real refund. Create another synthetic order for another test.

The owner can check a pending attempt from its order. Compare provider references against the test dashboard. Local expiry is 30 minutes, evaluated at reconciliation. A late verified capture can still resolve a pending or expired payment. Lost responses leave an initiating attempt. Verify before retrying anything. If the reference cannot be resolved use the provider dashboard. Signed duplicates do not create another receipt. Unverified callbacks return non-success. Provider retry and manual reconciliation are necessary while the local PC is offline.

## Qualification outstanding

Local automated tests mock HTTPS responses and exercise the actual parsers and storage transactions. No merchant credentials, public callbacks, actual checkout, UPI device or money transfer was tested. Before external qualification confirm domain ownership, provider test access, network isolation and supported callback shapes. Run duplicate, amount mismatch, crash and delayed-event drills before considering production. No claims of gateway pricing, tax or regulatory compliance.

Reports count gross cash and UPI by receipt issue time, subtract manual refunds by return time and include other recorded cash service sales. Estimates deduct recorded costs only. The period starts at local midnight, Monday or the first of the month. All-date unpaid totals count orders without any attempt. Sandbox orders and previously paid orders with a refund are excluded from that balance.
