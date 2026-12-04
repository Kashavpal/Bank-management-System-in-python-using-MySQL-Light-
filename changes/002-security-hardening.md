# 002 – Security hardening (no new libraries)
| Change | Protects against |
|---|---|
| Parameterized SQL (`?`) everywhere | SQL injection |
| Password hashing, 8+ chars with letters and numbers | stolen database leaking passwords |
| Account lockout: 5 wrong logins = 5 min lock; same error message for unknown email or wrong password | brute force, user enumeration |
| CSRF token on every POST form | forged requests from other sites |
| Session cookie: HttpOnly, SameSite=Lax, 15-minute expiry, cleared on login | session theft/fixation |
| Security headers (CSP, X-Frame-Options, nosniff, no-store) | XSS, clickjacking, cached pages |
| Role checks (`login_required("admin")`) | customers opening the admin page (returns 403) |
| `BEGIN IMMEDIATE` transactions | half-finished transfers, double spending |
| Secret key from env or generated file; admin password random or from `ADMIN_PASSWORD`; both git-ignored | secrets leaking on GitHub |
| Jinja auto-escaping, `debug=False` | XSS, debugger exposure |
