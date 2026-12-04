"""Bank Management System - Flask + SQLite. Run: python app.py"""
import csv, io, os, re, secrets, sqlite3, time
from contextlib import contextmanager
from datetime import timedelta
from functools import wraps
from flask import (Flask, g, render_template, request, redirect, url_for,
                   session, flash, abort, Response)
from werkzeug.security import generate_password_hash, check_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("BANK_DB", os.path.join(BASE, "bank.db"))
MAX_FAILS, LOCK_SECONDS = 5, 300
PER_TXN_LIMIT = 50_000_00   # Rs 50,000 per withdrawal/transfer (in paise)
DAILY_LIMIT = 100_000_00    # Rs 1,00,000 per day out of an account


def load_key():
    """Secret key from env, else generated once and stored (never hard-coded)."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = os.path.join(BASE, ".secret_key")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
    return open(path).read().strip()


app = Flask(__name__)
app.config.update(SECRET_KEY=load_key(), SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.environ.get("HTTPS") == "1",  # set HTTPS=1 when deployed behind HTTPS
                  MAX_CONTENT_LENGTH=16 * 1024,  # reject oversized requests
                 
                  PERMANENT_SESSION_LIFETIME=timedelta(minutes=15))

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
 pw_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'customer',
 failed INTEGER NOT NULL DEFAULT 0, locked_until INTEGER NOT NULL DEFAULT 0,
 must_change INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS accounts(
 id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
 acc_no TEXT UNIQUE NOT NULL, balance INTEGER NOT NULL DEFAULT 0 CHECK(balance>=0),
 frozen INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS deposit_requests(
 id INTEGER PRIMARY KEY, acc_id INTEGER NOT NULL REFERENCES accounts(id),
 amount INTEGER NOT NULL CHECK(amount>0), status TEXT NOT NULL DEFAULT 'pending',
 created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS audit_log(
 id INTEGER PRIMARY KEY, admin_id INTEGER, action TEXT NOT NULL, detail TEXT,
 created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS transactions(
 id INTEGER PRIMARY KEY, acc_id INTEGER NOT NULL REFERENCES accounts(id),
 kind TEXT NOT NULL, amount INTEGER NOT NULL, balance_after INTEGER NOT NULL,
 note TEXT, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
"""


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB, isolation_level=None)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db


@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d:
        d.close()


@contextmanager
def tx():
    """Atomic transaction: all-or-nothing (important for transfers)."""
    c = db()
    c.execute("BEGIN IMMEDIATE")
    try:
        yield c
        c.execute("COMMIT")
    except Exception:
        c.execute("ROLLBACK")
        raise


def init_db():
    c = sqlite3.connect(DB)
    c.executescript(SCHEMA)
    cols = [r[1] for r in c.execute('PRAGMA table_info(users)')]
    if 'must_change' not in cols:
        c.execute('ALTER TABLE users ADD COLUMN must_change INTEGER NOT NULL DEFAULT 0')
    if not c.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
        pw = os.environ.get("ADMIN_PASSWORD") or secrets.token_urlsafe(9)
        c.execute("INSERT INTO users(name,email,pw_hash,role) VALUES(?,?,?,'admin')",
                  ("Administrator", "admin@bank.local", generate_password_hash(pw)))
        c.commit()
        print(f"\n*** Admin created: admin@bank.local / {pw}  (shown once) ***\n")
    c.close()


# ---------- security helpers ----------
@app.before_request
def csrf_protect():
    if request.method == "POST":
        if not secrets.compare_digest(request.form.get("csrf", ""),
                                      session.get("csrf", "x")):
            abort(400)


@app.context_processor
def inject():
    session.setdefault("csrf", secrets.token_hex(16))
    return dict(csrf=session["csrf"], user_name=session.get("name"),
                role=session.get("role"))


@app.before_request
def force_password_change():
    if session.get('must_change') and request.endpoint not in ('change_password', 'logout', 'static'):
        return redirect(url_for('change_password'))


@app.after_request
def headers(r):
    r.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Cache-Control"] = "no-store"
    return r


def login_required(role=None):
    def deco(f):
        @wraps(f)
        def w(*a, **k):
            if "uid" not in session:
                return redirect(url_for("login"))
            if role and session.get("role") != role:
                abort(403)
            return f(*a, **k)
        return w
    return deco


@app.template_filter("money")
def money(c):
    return f"₹{c/100:,.2f}"


def strong(pw):
    return len(pw) >= 8 and re.search(r'\d', pw) and re.search(r'[A-Za-z]', pw)


def parse_amount(s):
    if not re.fullmatch(r"\d{1,9}(\.\d{1,2})?", s or ""):
        return None
    c = round(float(s) * 100)
    return c if c > 0 else None


def acc_no():
    return "AC" + "".join(secrets.choice("0123456789") for _ in range(10))


def my_account():
    return db().execute("SELECT * FROM accounts WHERE user_id=?", (session["uid"],)).fetchone()


def audit(action, detail=""):
    db().execute("INSERT INTO audit_log(admin_id,action,detail) VALUES(?,?,?)",
                 (session.get("uid"), action, detail))


def spent_today(c, acc_id):
    r = c.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE acc_id=? "
                  "AND kind IN ('withdraw','transfer out') AND date(created)=date('now')", (acc_id,)).fetchone()
    return r[0]


def log(c, acc, kind, amt, bal, note=""):
    c.execute("INSERT INTO transactions(acc_id,kind,amount,balance_after,note) VALUES(?,?,?,?,?)",
              (acc, kind, amt, bal, note))


# ---------- auth ----------
@app.route("/")
def home():
    return redirect(url_for("admin" if session.get("role") == "admin" else "dashboard"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name, email = request.form["name"].strip(), request.form["email"].strip().lower()
        pw = request.form["password"]
        if not (2 <= len(name) <= 60) or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            flash("Enter a valid name and email.")
        elif len(pw) < 8 or not re.search(r"\d", pw) or not re.search(r"[A-Za-z]", pw):
            flash("Password needs 8+ characters with letters and numbers.")
        else:
            try:
                with tx() as c:
                    uid = c.execute("INSERT INTO users(name,email,pw_hash) VALUES(?,?,?)",
                                    (name, email, generate_password_hash(pw))).lastrowid
                    c.execute("INSERT INTO accounts(user_id,acc_no) VALUES(?,?)", (uid, acc_no()))
                flash("Account created. Please log in.")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("That email is already registered.")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        u = db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if u and u["locked_until"] > time.time():
            flash("Too many attempts. Try again in a few minutes.")
        elif u and check_password_hash(u["pw_hash"], request.form["password"]):
            db().execute("UPDATE users SET failed=0, locked_until=0 WHERE id=?", (u["id"],))
            session.clear()
            session.permanent = True
            session.update(uid=u["id"], name=u["name"], role=u["role"],
                           must_change=bool(u["must_change"]), csrf=secrets.token_hex(16))
            return redirect(url_for("home"))
        else:
            if u:
                f = u["failed"] + 1
                lock = int(time.time()) + LOCK_SECONDS if f >= MAX_FAILS else 0
                db().execute("UPDATE users SET failed=?, locked_until=? WHERE id=?",
                             (0 if lock else f, lock, u["id"]))
            flash("Invalid email or password.")  # same message either way
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------- customer ----------
@app.route("/dashboard")
@login_required("customer")
def dashboard():
    a = my_account()
    t = db().execute("SELECT * FROM transactions WHERE acc_id=? ORDER BY id DESC LIMIT 20",
                     (a["id"],)).fetchall()
    pts = db().execute("SELECT balance_after b FROM transactions WHERE acc_id=? ORDER BY id DESC LIMIT 12",
                       (a["id"],)).fetchall()[::-1]
    pend = db().execute("SELECT COUNT(*) FROM deposit_requests WHERE acc_id=? AND status='pending'",
                        (a["id"],)).fetchone()[0]
    return render_template("dashboard.html", a=a, txs=t, pts=[p["b"] for p in pts], pend=pend)


@app.route("/<kind>", methods=["GET", "POST"])
@login_required("customer")
def action(kind):
    if kind not in ("deposit", "withdraw", "transfer"):
        abort(404)
    if request.method == "POST":
        amt = parse_amount(request.form.get("amount"))
        if not amt:
            flash("Enter a valid amount (max 2 decimals).")
        else:
            try:
                with tx() as c:
                    a = c.execute("SELECT * FROM accounts WHERE user_id=?", (session["uid"],)).fetchone()
                    if a["frozen"]:
                        raise ValueError("Your account is frozen. Contact the bank.")
                    if kind == "deposit":
                        c.execute("INSERT INTO deposit_requests(acc_id,amount) VALUES(?,?)", (a["id"], amt))
                    else:
                        if amt > a["balance"]:
                            raise ValueError("Insufficient balance.")
                        if amt > PER_TXN_LIMIT:
                            raise ValueError("Limit is Rs 50,000 per transaction.")
                        if spent_today(c, a["id"]) + amt > DAILY_LIMIT:
                            raise ValueError("Daily limit of Rs 1,00,000 would be exceeded.")
                        nb = a["balance"] - amt
                        if kind == "withdraw":
                            c.execute("UPDATE accounts SET balance=? WHERE id=?", (nb, a["id"]))
                            log(c, a["id"], "withdraw", amt, nb)
                        else:
                            to = c.execute("SELECT * FROM accounts WHERE acc_no=?",
                                           (request.form.get("to", "").strip().upper(),)).fetchone()
                            if not to or to["id"] == a["id"] or to["frozen"]:
                                raise ValueError("Receiver account not available.")
                            c.execute("UPDATE accounts SET balance=? WHERE id=?", (nb, a["id"]))
                            c.execute("UPDATE accounts SET balance=balance+? WHERE id=?", (amt, to["id"]))
                            log(c, a["id"], "transfer out", amt, nb, to["acc_no"])
                            log(c, to["id"], "transfer in", amt, to["balance"] + amt, a["acc_no"])
                flash("Deposit request sent. The admin will approve it." if kind == "deposit" else f"{kind.title()} successful.")
                return redirect(url_for("dashboard"))
            except ValueError as e:
                flash(str(e))
    return render_template("action.html", kind=kind)


# ---------- admin ----------
@app.route("/admin/settings", methods=["GET", "POST"])
@login_required("admin")
def admin_settings():
    u = db().execute("SELECT * FROM users WHERE id=?", (session["uid"],)).fetchone()
    if request.method == "POST":
        cur_pw = request.form.get("current_password", "")
        new_email = request.form.get("email", "").strip().lower()
        new_pw = request.form.get("new_password", "")
        if not check_password_hash(u["pw_hash"], cur_pw):
            flash("Current password is wrong.")
        elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", new_email):
            flash("Enter a valid email.")
        elif new_pw and not strong(new_pw):
            flash("New password needs 8+ characters with letters and numbers.")
        else:
            try:
                with tx() as c:
                    if new_pw:
                        c.execute("UPDATE users SET email=?, pw_hash=? WHERE id=?",
                                 (new_email, generate_password_hash(new_pw), u["id"]))
                    else:
                        c.execute("UPDATE users SET email=? WHERE id=?", (new_email, u["id"]))
                    audit("admin credentials changed", f"email set to {new_email}")
                session["name"] = u["name"]
                flash("Admin details updated. Please log in again.")
                session.clear()
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("That email is already in use.")
    return render_template("admin_settings.html", email=u["email"])


@app.route("/admin/deposit/<int:rid>/<decision>", methods=["POST"])
@login_required("admin")
def deposit_decision(rid, decision):
    if decision not in ("approve", "reject"):
        abort(404)
    with tx() as c:
        r = c.execute("SELECT * FROM deposit_requests WHERE id=? AND status='pending'", (rid,)).fetchone()
        if not r:
            flash("Request already handled.")
            return redirect(url_for("admin"))
        if decision == "approve":
            acc = c.execute("SELECT * FROM accounts WHERE id=?", (r["acc_id"],)).fetchone()
            nb = acc["balance"] + r["amount"]
            c.execute("UPDATE accounts SET balance=? WHERE id=?", (nb, acc["id"]))
            log(c, acc["id"], "deposit", r["amount"], nb, "approved by admin")
        c.execute("UPDATE deposit_requests SET status=? WHERE id=?",
                  ("approved" if decision == "approve" else "rejected", rid))
        c.execute("INSERT INTO audit_log(admin_id,action,detail) VALUES(?,?,?)",
                  (session["uid"], f"deposit {decision}", f"request {rid}, {r['amount']/100:.2f}"))
    flash(f"Deposit {decision}d.")
    return redirect(url_for("admin"))


@app.route("/statement.csv")
@login_required("customer")
def statement():
    a = my_account()
    rows = db().execute("SELECT created,kind,amount,balance_after,note FROM transactions "
                        "WHERE acc_id=? ORDER BY id", (a["id"],)).fetchall()
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Date", "Type", "Amount (INR)", "Balance after (INR)", "Note"])
    for r in rows:
        w.writerow([r["created"], r["kind"], f"{r['amount']/100:.2f}", f"{r['balance_after']/100:.2f}",
                    ("'" + r["note"]) if r["note"] and r["note"][0] in "=+-@" else r["note"] or ""])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=statement_{a['acc_no']}.csv"})


@app.route("/change-password", methods=["GET", "POST"])
@login_required()
def change_password():
    if request.method == "POST":
        u = db().execute("SELECT * FROM users WHERE id=?", (session["uid"],)).fetchone()
        old, new = request.form["old"], request.form["new"]
        if not check_password_hash(u["pw_hash"], old):
            flash("Current password is wrong.")
        elif not strong(new) or new == old:
            flash("New password needs 8+ characters with letters and numbers, and must be different.")
        else:
            db().execute("UPDATE users SET pw_hash=?, must_change=0 WHERE id=?",
                         (generate_password_hash(new), u["id"]))
            session["must_change"] = False
            flash("Password changed.")
            return redirect(url_for("home"))
    return render_template("change_password.html")


@app.route("/admin/reset", methods=["POST"])
@login_required("admin")
def admin_reset():
    acc = request.form.get("acc_no", "").strip().upper()
    email = request.form.get("email", "").strip().lower()
    new = request.form.get("new", "")
    row = db().execute("SELECT u.id, u.name FROM users u JOIN accounts a ON a.user_id=u.id "
                       "WHERE a.acc_no=? AND u.email=? AND u.role='customer'", (acc, email)).fetchone()
    if not row:
        flash("No customer matches that account number and email.")
    elif not strong(new):
        flash("Temporary password needs 8+ characters with letters and numbers.")
    else:
        db().execute("UPDATE users SET pw_hash=?, must_change=1, failed=0, locked_until=0 WHERE id=?",
                     (generate_password_hash(new), row["id"]))
        audit("password reset", f"user {row['name']} ({acc})")
        flash(f"Password reset for {row['name']}. They must change it at next login.")
    return redirect(url_for("admin"))


@app.route("/admin")
@login_required("admin")
def admin():
    d = db()
    stats = d.execute("SELECT (SELECT COUNT(*) FROM users WHERE role='customer') users,"
                      " COALESCE((SELECT SUM(balance) FROM accounts),0) total,"
                      " (SELECT COUNT(*) FROM transactions) txs").fetchone()
    custs = d.execute("SELECT u.name,u.email,a.id aid,a.acc_no,a.balance,a.frozen FROM users u "
                      "JOIN accounts a ON a.user_id=u.id ORDER BY u.id").fetchall()
    recent = d.execute("SELECT t.*,a.acc_no FROM transactions t JOIN accounts a ON a.id=t.acc_id "
                       "ORDER BY t.id DESC LIMIT 15").fetchall()
    kinds = d.execute("SELECT kind, COUNT(*) n FROM transactions GROUP BY kind").fetchall()
    mx = max([k["n"] for k in kinds] or [1])
    pending = d.execute("SELECT r.id,r.amount,r.created,a.acc_no,u.name FROM deposit_requests r "
                        "JOIN accounts a ON a.id=r.acc_id JOIN users u ON u.id=a.user_id "
                        "WHERE r.status='pending' ORDER BY r.id").fetchall()
    audits = d.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT 10").fetchall()
    return render_template("admin.html", s=stats, custs=custs, recent=recent, kinds=kinds, mx=mx,
                           pending=pending, audits=audits)


@app.route("/admin/toggle/<int:aid>", methods=["POST"])
@login_required("admin")
def toggle(aid):
    db().execute("UPDATE accounts SET frozen=1-frozen WHERE id=?", (aid,))
    audit("freeze/unfreeze", f"account id {aid}")
    return redirect(url_for("admin"))


if __name__ == "__main__":
    init_db()
    app.run(debug=False)  # never enable debug in production
