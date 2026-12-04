# 004 - Admin password reset (forgot password)
**Problem:** a customer who forgets their password was locked out. Nobody can read the old password because only a hash is stored.
**Solution (no new libraries):**
- Admin panel has a "Reset customer password" box. The admin verifies the customer in person (ID proof), then enters the account number and email. Both must match.
- Admin sets a temporary password. A `must_change` flag is saved on the user.
- At next login the customer is forced to `/change-password` and cannot use anything else until they pick a new password.
- Reset also clears any lockout so the customer can log in right away.
**Database change:** new column `users.must_change`. Older `bank.db` files are upgraded automatically.
**Security notes:** admin never sees the old password; only admins can reset (customers get 403/400); new password must be strong and different from the temporary one; CSRF protected.
**Tested:** wrong email rejected, reset works, old password stops working, temp login forces change, same password rejected, new password works, customers cannot call the reset.
**Future (for scale):** email or OTP self-service reset, as discussed.
