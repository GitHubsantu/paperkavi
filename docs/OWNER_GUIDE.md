# PaperKavi at the counter

Use disposable data during qualification. Keep public traffic, real printing and money transfers off. See [Windows setup](DEPLOYMENT.md).

1. Start the station and open [the team console](http://localhost:8001/). Enter the one-time code from setup-code.txt in the private data folder and choose a password. Review shop hours, price per printed side in paise, public contact, order pause and retention. Use the login name owner after setup. See [recovery](SECURITY.md).
2. In **Team**, give each person their own account. Verify the role and any permissions removed before saving. Disable departing users promptly. Use the activity list to review sensitive actions. Sign out and lock Windows when leaving.
3. For counter documents choose **New walk-in**. For online orders search the pickup code. Inspect every preview, quantity, page range, duplex setting and amount before approval. Treat originals as hostile. Downloads create separate sensitive copies. Use a restricted viewer and dispose of the copies. For corrections, use the steps below. Avoid collecting twice.
4. Confirm cash only after counting it. For UPI check the shop’s actual credit independently. During testing use only simulated records. Review the [payment guide](PAYMENTS.md) for receipts, sandbox status, duplicate callbacks and completed refunds. Verify the full amount before dispatch. The test gateway cannot authorize printing.
5. Choose the simulated device and confirm each job. Run the [simulation command](PRINTING.md). Review the queue. An uncertain result requires a physical check before retry. Pausing dispatch prevents new claims. Stop the physical printer directly for an emergency. A simulated job never becomes ready.
6. For a future qualified real order, check printed output before marking each job ready. Confirm pickup only after matching the pickup code, payment and handover. The retention period starts at collection.
7. Use **Reports** for today, this week or this month. Enter other cash sales separately from print receipts. Enter paid expenses once. Check cash and UPI against the drawer and bank records. Export summary CSV if required. Count supplies manually and enter signed quantity changes with a low-stock threshold. Profit is an estimate based on entered costs.
8. At closing, pause intake, resolve open jobs and payments, sign out and stop the station. Follow the [backup procedure](BACKUP_RECOVERY.md). Check logs for retention failures, review uncollected jobs and remove unmanaged external copies under the shop’s approved policy.

Review [known limitations](KNOWN_ISSUES.md) before any pilot. Tax, privacy, printer and payment qualification are outstanding.

## Before taking payment

- In settings, enter holiday dates as comma-separated YYYY-MM-DD values. These close the public shop for the selected local days. Walk-ins remain available.
- For a walk-in, authorized staff can enter a discount in paise below the subtotal. Verify the discounted amount when reviewing the quote.
- For an externally revised document, open New walk-in, upload the corrected file, and return to the original order without submitting the draft. Open Replace file, review the entire matching draft, verify the customer’s consent and confirm. The page count must match. Only one replacement per line is allowed. Review and approve again. The submitted version remains available for comparison.
- For a different page count or price, choose Close this order and request a correction. Decline and cancellation are also permanent. No change is allowed after a payment attempt or print job exists. Review any external funds before closing. Ask the customer to start a new order if needed.
