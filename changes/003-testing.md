# 003 – Testing done
Automated checks passed: registration, login, deposit (1000.50), transfer (200), overdraw rejected,
balances correct (800.50 / 200.00), POST without CSRF token = 400, customer opening /admin = 403,
admin login works, 5 wrong passwords locks the account, SQL injection text in the login form fails safely.
**Known limits (be honest in your presentation):** use HTTPS and a production server (gunicorn) when deploying; add rate limiting and email OTP for real-world use.

## Update after changes 004 and 005
Also tested: admin password reset flow, deposit request not changing balance until approved, double approval blocked, per-transaction limit, daily limit, CSV download (customer only), audit log entries, chart present on dashboard.
Note: the first test script used instant deposits, so its balance lines now show 0 until the admin approves.
