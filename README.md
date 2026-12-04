# SecureBank – Bank Management System (Python, Flask, SQLite)
A secure banking web app: customer accounts, deposits, withdrawals, transfers, transaction history and an admin panel.

## Run
```
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000. On first run the terminal prints the **admin login** (`admin@bank.local` + a random password, shown once).
To choose it yourself: set `ADMIN_PASSWORD` before the first run.


## Screenshots
| | |
|---|---|
| **Login** ![Login](screenshots/01-login.png) | **Register** ![Register](screenshots/02-register.png) |
| **Customer dashboard** ![Dashboard](screenshots/03-customer-dashboard.png) | **Deposit request** ![Deposit](screenshots/04-deposit-request.png) |
| **Admin panel** ![Admin](screenshots/05-admin-panel-top.png) | **Customers, transactions & audit log** ![Admin 2](screenshots/06-admin-customers-audit.png) |
| **Balance trend chart** ![Chart](screenshots/07-dashboard-balance-chart.png) | **Database (SQLite)** ![Database](screenshots/08-database-view.png) |

## Features
Customer: register, login, deposit request, withdraw, transfer, balance chart, CSV statement, change password.
Admin: stats, approve/reject deposits, freeze accounts, reset passwords, audit log.
Limits: Rs 50,000 per transaction and Rs 1,00,000 per day.

## Forgot password
The customer contacts the admin with ID proof. The admin verifies account number and email, sets a temporary password, and the customer must change it at next login.

## Structure
`app.py` backend · `templates/` pages · `bank.db` created automatically · `changes/` step-by-step log of every change, library and reason.

## Security
See `changes/002-security-hardening.md`. Educational project: not for real money.
