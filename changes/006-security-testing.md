# 006 - Security testing report
Tested with automated scripts (Flask test client): **about 120 checks, all passing** (one test expectation was wrong, not the app).

| Area | What was attacked | Result |
|---|---|---|
| SQL injection | 6 classic payloads (`' OR 1=1 --`, `DROP TABLE`, `UNION SELECT`...) in login, register, transfer, admin reset, query strings | All rejected, tables intact. Every query uses `?` placeholders. |
| XSS | `<script>` in name and transfer fields | Escaped on every page; CSP blocks inline scripts |
| Access control | Anonymous and customer users hitting every protected page, admin actions, deposit approval, password reset | Redirected to login or 403 |
| CSRF | Every POST without or with a wrong token | 400 rejected |
| Money logic | Negative, zero, text, 1e9, NaN, inf, 3 decimals; self-transfer; approving a deposit twice; limits | All rejected; total money conserved; database also refuses negative balance |
| Race condition | 8 withdrawals at the same time from a balance that covers only one | Exactly one succeeded, no double spending |
| Login and sessions | Lockout, user enumeration, weak passwords, session fixation, cookie flags, 15-min expiry, logout | All safe |
| Forced password change | Visiting pages with a temporary password | Always redirected to change password |
| Information leaks | `.env`, `.secret_key`, `bank.db`, `app.py`, `.git`, path traversal, null byte, huge URL and fields, debug pages | Nothing served, no stack traces |
| Code scan | f-string SQL, eval/exec, `|safe`, hard-coded secret, debug mode, missing CSRF fields | None found |

**"API hiding"/route mapping:** the app has no public API; only the fixed routes exist, unknown paths return 404, and source, database and secret files are never served.

**Small hardening added:** `MAX_CONTENT_LENGTH` (16 KB request cap) and optional `SESSION_COOKIE_SECURE` (set environment variable `HTTPS=1` when deployed with HTTPS).

## Honest limits (say these in your presentation)
- This is a strong student-level test, **not a professional penetration test**. No software can honestly be called "unhackable".
- Tests used Flask's test client, not a real browser, and not a real network.
- Still missing for production: HTTPS, rate limiting per IP, a production server (gunicorn), backups, email OTP, monitoring.
