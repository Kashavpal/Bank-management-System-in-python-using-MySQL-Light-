# 001 – Initial build
**What:** `app.py` (backend), `templates/` (UI), `requirements.txt`, `.gitignore`.
**Why Flask:** small, easy to explain in a viva, and a good fit for a college project.
**Why SQLite (`sqlite3`, built into Python):** a real SQL database with no install. Tables: `users`, `accounts`, `transactions` (foreign keys + `CHECK(balance>=0)`).
**Libraries added**
| Library | Why |
|---|---|
| Flask | web framework: routes, templates, sessions |
| Werkzeug (comes with Flask) | password hashing (`generate_password_hash`) |
| sqlite3, secrets, re, os, time (standard library) | database, secure random values, input validation, config, lockout timing |
**Money is stored as integer paise** (not floats) so there are no rounding errors.
**Features:** register, login, deposit, withdraw, transfer, transaction history, admin panel (stats, activity bars, freeze/unfreeze accounts).
