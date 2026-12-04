# 005 - Feature upgrades (no new libraries)
Added `csv` and `io` from the Python standard library only. Nothing to install.

| Feature | What changed | Why |
|---|---|---|
| Admin-approved deposits | Customer deposit now creates a row in new table `deposit_requests` (status pending). Admin approves or rejects on the admin page. Balance changes only on approval, inside one atomic transaction. A request cannot be approved twice. | Before, anyone could print money by depositing to themselves. This models a real cash deposit at a branch. |
| Transaction limits | Rs 50,000 per withdrawal/transfer and Rs 1,00,000 per day out of an account (`PER_TXN_LIMIT`, `DAILY_LIMIT` at top of app.py). | Limits damage if an account is compromised. Easy to change. |
| Statement download | `/statement.csv` gives the customer's own transactions as a CSV file. Cells starting with = + - @ are prefixed with a quote. | Statements are standard in banking. The prefix stops CSV formula injection in Excel. |
| Audit log | New table `audit_log`. Freeze/unfreeze, password reset and deposit decisions are recorded with time and admin id. Last 10 shown on the admin page. | Accountability: you can see who did what. |
| Balance chart | Pure SVG line chart of the last 12 balances on the customer dashboard. | Visual for the presentation, with no chart library and no JavaScript, so the strict security policy stays intact. |

**Removed/changed behaviour:** instant self-deposit is gone (now needs approval).
**Skipped on purpose:** loans and email OTP, because they are harder to explain and test.
