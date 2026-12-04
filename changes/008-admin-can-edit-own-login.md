# 008 - Admin can change their own email and password
**What:** new page `/admin/settings`, linked from the admin panel.
**How it works:** admin enters their current password, a new email, and optionally a new password. On success, every admin session is logged out and they sign in again with the new details. Logged in the audit log.
**Security:** requires the current password (so a hijacked open session alone isn't enough), new password must be strong, email must be valid and not already used, CSRF protected, admin-only.
**Tested:** wrong current password rejected, update logs out, old login stops working, new email+password works, non-admin cannot reach it.
