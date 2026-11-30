"""Explore Duniya 2.0 - Flask application.

Run:  python app.py   ->   http://127.0.0.1:5000
"""

import re
import secrets
from datetime import date, datetime

from flask import (
    Flask,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

import chatbot
import config
import db as database
import mailer

app = Flask(__name__)
app.config["SECRET_KEY"] = config.SECRET_KEY
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

database.init_db(app)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.I)


# ==========================================================================
# request helpers
# ==========================================================================
@app.before_request
def _before():
    g.user = None
    uid = session.get("uid")
    if uid:
        row = database.get_db().execute(
            "SELECT id, name, age, email, created_at FROM users WHERE id = ?", (uid,)
        ).fetchone()
        g.user = row
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)


@app.context_processor
def _ctx():
    return {
        "current_user": g.get("user"),
        "is_admin": bool(g.get("user") and g.user["email"].lower() in config.ADMIN_EMAILS),
        "csrf_token": lambda: session.get("csrf"),
        "smtp_status": mailer.status(),
        "config_admin_emails": config.ADMIN_EMAILS,
        "today": date.today().isoformat(),
        "now_year": datetime.now().year,
    }


def _json_error(msg, code=400, **extra):
    return jsonify({"ok": False, "error": msg, **extra}), code


def _require_user():
    if not g.user:
        return None
    return g.user


def _require_admin():
    if not g.user:
        return _json_error("Please log in first.", 401)
    if g.user["email"].lower() not in config.ADMIN_EMAILS:
        return _json_error("Admin access denied for this email.", 403)
    return None


# ==========================================================================
# pages
# ==========================================================================
@app.route("/")
def index():
    conn = database.get_db()
    featured = conn.execute(
        "SELECT * FROM packages ORDER BY id LIMIT 3"
    ).fetchall()
    stats = {
        "packages": conn.execute("SELECT COUNT(*) FROM packages").fetchone()[0],
        "travellers": conn.execute("SELECT COALESCE(SUM(total_travellers),0) FROM bookings").fetchone()[0],
        "users": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "destinations": conn.execute("SELECT COUNT(DISTINCT country) FROM packages").fetchone()[0],
    }
    return render_template("index.html", featured=featured, stats=stats)


@app.route("/app")
def app_page():
    """Installable mobile app shell (same API, minimal UI)."""
    return render_template("app.html")


@app.route("/packages")
def packages_page():
    packages = database.get_db().execute(
        "SELECT * FROM packages ORDER BY price_per_person ASC"
    ).fetchall()
    return render_template("packages.html", packages=packages)


@app.route("/login")
def login_page():
    if g.user:
        return redirect(url_for("index"))
    return render_template("login.html")


@app.route("/signup")
def signup_page():
    if g.user:
        return redirect(url_for("index"))
    return render_template("signup.html")


@app.route("/bookings")
def bookings_page():
    if not g.user:
        return redirect(url_for("login_page", next="bookings"))
    conn = database.get_db()
    rows = conn.execute(
        """SELECT b.*, p.name AS package_name, p.emoji, p.location, p.duration
             FROM bookings b JOIN packages p ON p.id = b.package_id
            WHERE b.user_id = ? ORDER BY b.created_at DESC""",
        (g.user["id"],),
    ).fetchall()
    return render_template("bookings.html", bookings=rows)


@app.route("/admin")
def admin_page():
    if not g.user:
        return redirect(url_for("login_page", next="admin"))
    if g.user["email"].lower() not in config.ADMIN_EMAILS:
        return render_template("forbidden.html", code=403, title="No access"), 403
    conn = database.get_db()
    data = {
        "packages": conn.execute("SELECT * FROM packages ORDER BY id DESC").fetchall(),
        "users": conn.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall(),
        "bookings": conn.execute(
            """SELECT b.*, u.name AS user_name, u.email, p.name AS package_name, p.emoji
                 FROM bookings b
                 JOIN users u    ON u.id = b.user_id
                 JOIN packages p ON p.id = b.package_id
                ORDER BY b.created_at DESC"""
        ).fetchall(),
        "totals": {
            "users": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "packages": conn.execute("SELECT COUNT(*) FROM packages").fetchone()[0],
            "bookings": conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0],
            "revenue": conn.execute(
                "SELECT COALESCE(SUM(total_cost),0) FROM bookings WHERE status='confirmed'"
            ).fetchone()[0],
        },
    }
    return render_template("admin.html", data=data)


# ==========================================================================
# auth API  (email is the UNIQUE key for every detail)
# ==========================================================================
@app.route("/api/signup", methods=["POST"])
def api_signup():
    p = request.get_json(silent=True) or {}
    name = str(p.get("name") or "").strip()
    age = str(p.get("age") or "").strip()
    email = str(p.get("email") or "").strip().lower()
    password = str(p.get("password") or "")
    confirm = str(p.get("confirm") or "")

    if len(name) < 2:
        return _json_error("Please enter your full name.")
    if not EMAIL_RE.match(email):
        return _json_error("That email doesn't look valid.")
    if not age.isdigit() or not (5 <= int(age) <= 120):
        return _json_error("Please enter a valid age.")
    if len(password) < 6:
        return _json_error("Password must be at least 6 characters.")
    if password != confirm:
        return _json_error("Passwords do not match.")

    conn = database.get_db()
    exists = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if exists:
        return _json_error(
            "That email is already registered. Every detail is unique to one email - "
            "just log in instead.",
            409,
        )
    try:
        cur = conn.execute(
            "INSERT INTO users (name, age, email, password) VALUES (?, ?, ?, ?)",
            (name.title(), int(age), email, database.hash_password(password)),
        )
        conn.commit()
    except Exception:
        return _json_error("Could not create the account, please try again.", 500)

    session.clear()
    session["uid"] = cur.lastrowid
    session["csrf"] = secrets.token_hex(16)
    return jsonify({"ok": True, "name": name.title(), "email": email})


@app.route("/api/login", methods=["POST"])
def api_login():
    p = request.get_json(silent=True) or {}
    email = str(p.get("email") or "").strip().lower()
    password = str(p.get("password") or "")

    if not EMAIL_RE.match(email):
        return _json_error("Please enter a valid email address.")

    conn = database.get_db()
    row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if not row or not database.verify_password(password, row["password"]):
        return _json_error("Incorrect email or password.", 401)

    session.clear()
    session["uid"] = row["id"]
    session["csrf"] = secrets.token_hex(16)
    admin = email in config.ADMIN_EMAILS
    return jsonify({"ok": True, "name": row["name"], "email": email, "is_admin": admin})


@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"ok": True})


@app.route("/api/status")
def api_status():
    return jsonify(
        {
            "ok": True,
            "user": (
                {"name": g.user["name"], "email": g.user["email"]}
                if g.user
                else None
            ),
            "is_admin": bool(g.user and g.user["email"].lower() in config.ADMIN_EMAILS),
            "smtp": mailer.status(),
            "csrf": session.get("csrf"),
        }
    )


# ==========================================================================
# bookings API
# ==========================================================================
@app.route("/api/packages")
def api_packages():
    rows = database.get_db().execute(
        "SELECT * FROM packages ORDER BY price_per_person ASC"
    ).fetchall()
    return jsonify({"ok": True, "packages": [dict(r) for r in rows]})


@app.route("/api/bookings/me")
def api_my_bookings():
    user = _require_user()
    if user is None:
        return _json_error("Please log in first.", 401)
    rows = database.get_db().execute(
        """SELECT b.*, p.name AS package_name, p.location, p.duration, p.emoji
             FROM bookings b JOIN packages p ON p.id = b.package_id
            WHERE b.user_id = ? ORDER BY b.created_at DESC""",
        (user["id"],),
    ).fetchall()
    return jsonify({"ok": True, "bookings": [dict(r) for r in rows]})


@app.route("/api/bookings", methods=["POST"])
def api_create_booking():
    user = _require_user()
    if user is None:
        return _json_error("Please log in to book a trip.", 401)

    p = request.get_json(silent=True) or {}
    package_id = p.get("package_id")
    travel_date = str(p.get("travel_date") or "").strip()
    try:
        males = max(0, int(p.get("males") or 0))
        females = max(0, int(p.get("females") or 0))
        children = max(0, int(p.get("children") or 0))
    except (TypeError, ValueError):
        return _json_error("Traveller counts must be numbers.")

    total = males + females + children
    if total < 1:
        return _json_error("Add at least one traveller.")
    if total > 60:
        return _json_error("For groups above 60, please call our travel desk.")
    if not travel_date:
        return _json_error("Please choose a travel date.")
    try:
        trip_day = datetime.strptime(travel_date, "%Y-%m-%d").date()
    except ValueError:
        return _json_error("Date must be in YYYY-MM-DD format.")
    if trip_day < date.today():
        return _json_error("Travel date cannot be in the past.")
    if trip_day > date(date.today().year + 3, 12, 31):
        return _json_error("Bookings open up to 3 years ahead.")

    conn = database.get_db()
    pkg = conn.execute("SELECT * FROM packages WHERE id = ?", (package_id,)).fetchone()
    if not pkg:
        return _json_error("That package no longer exists.", 404)

    total_cost = int(pkg["price_per_person"]) * total
    code = "ED-" + secrets.token_hex(3).upper()

    cur = conn.execute(
        """INSERT INTO bookings
           (code, user_id, package_id, travel_date, males, females, children,
            total_travellers, total_cost)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (code, user["id"], pkg["id"], travel_date, males, females, children, total, total_cost),
    )
    conn.commit()

    mail_ctx = {
        "code": code,
        "name": user["name"],
        "package": pkg["name"],
        "location": pkg["location"],
        "date": trip_day.strftime("%d %b %Y"),
        "travellers": str(total),
        "total": total_cost,
    }
    mail_result = mailer.send_booking_confirmation(user["email"], mail_ctx)

    conn.execute(
        "UPDATE bookings SET email_status = ? WHERE id = ?",
        ("sent" if mail_result["sent"] else mail_result["mode"], cur.lastrowid),
    )
    conn.commit()

    return jsonify(
        {
            "ok": True,
            "booking": {
                "id": cur.lastrowid,
                "code": code,
                "package": pkg["name"],
                "emoji": pkg["emoji"],
                "location": pkg["location"],
                "date": trip_day.strftime("%d %b %Y"),
                "travellers": total,
                "total": total_cost,
                "email_to": user["email"],
            },
            "email": mail_result,
        }
    )


@app.route("/api/bookings/<int:booking_id>", methods=["DELETE"])
def api_cancel_booking(booking_id):
    user = _require_user()
    if user is None:
        return _json_error("Please log in first.", 401)

    conn = database.get_db()
    row = conn.execute(
        """SELECT b.*, p.name AS package_name FROM bookings b
             JOIN packages p ON p.id = b.package_id
            WHERE b.id = ?""",
        (booking_id,),
    ).fetchone()
    if not row:
        return _json_error("Booking not found.", 404)

    admin = user["email"].lower() in config.ADMIN_EMAILS
    if row["user_id"] != user["id"] and not admin:
        return _json_error("You can only cancel your own bookings.", 403)

    conn.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
    conn.commit()

    return jsonify(
        {
            "ok": True,
            "message": f"Booking {row['code']} for {row['package_name']} has been cancelled.",
            "email_to": user["email"],
        }
    )


# ==========================================================================
# admin API (email-whitelist driven)
# ==========================================================================
@app.route("/api/admin/packages", methods=["POST"])
def api_admin_add_package():
    err = _require_admin()
    if err:
        return err

    p = request.get_json(silent=True) or {}
    name = str(p.get("name") or "").strip()
    location = str(p.get("location") or "").strip()
    country = str(p.get("country") or "India").strip() or "India"
    duration = str(p.get("duration") or "").strip()
    try:
        price = int(p.get("price") or 0)
    except (TypeError, ValueError):
        return _json_error("Price must be a number.")
    description = str(p.get("description") or "").strip()
    emoji = str(p.get("emoji") or "🧳").strip() or "🧳"
    best_time = str(p.get("best_time") or "").strip()

    if not name or not location or not duration:
        return _json_error("Name, destination and duration are required.")
    if price <= 0:
        return _json_error("Price must be greater than 0.")
    if len(description) < 10:
        return _json_error("Write at least a short description (10+ characters).")

    conn = database.get_db()
    if conn.execute("SELECT id FROM packages WHERE name = ?", (name,)).fetchone():
        return _json_error("A package with that name already exists.", 409)

    theme = conn.execute("SELECT COUNT(*) FROM packages").fetchone()[0] % 6
    cur = conn.execute(
        """INSERT INTO packages (name, location, country, duration, price_per_person,
                                 emoji, theme, best_time, description)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (name, location, country, duration, price, emoji, theme, best_time, description),
    )
    conn.commit()
    return jsonify({"ok": True, "id": cur.lastrowid, "message": f"'{name}' added."})


@app.route("/api/admin/packages/<int:package_id>", methods=["DELETE"])
def api_admin_delete_package(package_id):
    err = _require_admin()
    if err:
        return err
    conn = database.get_db()
    pkg = conn.execute("SELECT * FROM packages WHERE id = ?", (package_id,)).fetchone()
    if not pkg:
        return _json_error("Package not found.", 404)
    bookings = conn.execute(
        "SELECT COUNT(*) FROM bookings WHERE package_id = ?", (package_id,)
    ).fetchone()[0]
    if bookings:
        return _json_error(
            f"'{pkg['name']}' has {bookings} booking(s) attached - remove those first.",
            409,
        )
    conn.execute("DELETE FROM packages WHERE id = ?", (package_id,))
    conn.commit()
    return jsonify({"ok": True, "message": f"'{pkg['name']}' removed."})


@app.route("/api/admin/bookings", methods=["GET"])
def api_admin_bookings():
    err = _require_admin()
    if err:
        return err
    rows = database.get_db().execute(
        """SELECT b.*, u.name AS user_name, u.email, p.name AS package_name, p.emoji
             FROM bookings b JOIN users u ON u.id = b.user_id
             JOIN packages p ON p.id = b.package_id
            ORDER BY b.created_at DESC"""
    ).fetchall()
    return jsonify({"ok": True, "bookings": [dict(r) for r in rows]})


# ==========================================================================
# chatbot
# ==========================================================================
@app.route("/api/chat", methods=["POST"])
def api_chat():
    p = request.get_json(silent=True) or {}
    message = str(p.get("message") or "")[:800]
    result = chatbot.respond(message, user=g.user, db=database.get_db())
    result["ok"] = True
    result["who"] = (g.user["name"].split()[0] if g.user else None)
    return jsonify(result)


# ==========================================================================
# error pages
# ==========================================================================
@app.errorhandler(404)
def _404(_e):
    if request.path.startswith("/api/"):
        return _json_error("Not found.", 404)
    return render_template("forbidden.html", code=404, title="Lost?"), 404


@app.errorhandler(403)
def _403(_e):
    return render_template("forbidden.html", code=403, title="No access"), 403


if __name__ == "__main__":
    print(f"Admin emails (whitelist): {sorted(config.ADMIN_EMAILS)}")
    print(f"SMTP: {'configured' if mailer.smtp_ready() else 'not configured -> simulated receipts'}")
    app.run(debug=True, port=5000)
