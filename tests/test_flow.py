"""End-to-end smoke test for Explore Duniya 2.0.

Runs against a throwaway server + database (see tests/README note in the
main README) so it never touches real user data.

    python tests/test_flow.py            # defaults to http://127.0.0.1:5001
    python tests/test_flow.py http://127.0.0.1:5000
"""

import json
import sys
import time
import urllib.error
import urllib.request

# Windows consoles default to cp1252, which cannot print the emoji used in
# package names / test details.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5001"
ADMIN_EMAIL = "admin.test@example.com"
STAMP = int(time.time() * 1000)

JAR = {}
RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((bool(ok), name, detail))


def cookie_header():
    return "; ".join(f"{k}={v}" for k, v in JAR.items())


def absorb(headers):
    for c in headers.get_all("Set-Cookie") or []:
        kv = c.split(";", 1)[0]
        k, _, v = kv.partition("=")
        JAR[k.strip()] = v.strip()


def request(path, method="GET", body=None, want_status=None):
    """Perform a request with the shared cookie jar. Returns (status, data)."""
    headers = {"Cookie": cookie_header()} if JAR else {}
    data = None
    if method != "GET":
        token = csrf_token()
        headers["X-CSRF-Token"] = token
        headers["Cookie"] = cookie_header()
        headers["Content-Type"] = "application/json"
        data = json.dumps(body if body is not None else {}).encode()

    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as res:
            status, raw = res.status, res.read()
            absorb(res.headers)
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read()
        absorb(e.headers)
    except Exception as e:  # connection error
        return 0, {"error": str(e)}

    parsed = None
    try:
        parsed = json.loads(raw.decode() or "null")
    except Exception:
        parsed = None
    if want_status is not None:
        check(f"{method} {path} -> {want_status}", status == want_status, f"got {status}")
    return status, parsed


def csrf_token():
    req = urllib.request.Request(BASE + "/login", headers={"Cookie": cookie_header()} if JAR else {})
    with urllib.request.urlopen(req) as res:
        html = res.read().decode()
        absorb(res.headers)
    marker = 'name="csrf-token" content="'
    i = html.find(marker)
    return html[i + len(marker): html.find('"', i + len(marker))] if i >= 0 else ""


def get_html(path):
    req = urllib.request.Request(BASE + path, headers={"Cookie": cookie_header()} if JAR else {})
    try:
        with urllib.request.urlopen(req) as res:
            return res.status, res.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


# ---------------------------------------------------------------- pages ----
for page in ["/", "/packages", "/login", "/signup", "/bookings", "/app", "/admin"]:
    status, html = get_html(page)
    check(
        f"GET {page}",
        status in (200, 302, 403),
        f"status={status}",
    )
    check(f"GET {page} has theme toggle", 'id="themeBtn"' in html or status in (302, 403))

# ------------------------------------------------------------- assets ------
status, css = get_html("/static/css/style.css")
check("CSS loads", status == 200)
check("CSS has dark theme variables", '[data-theme="dark"]' in css)
check("CSS has toggle button styles", ".theme-btn{" in css)
check("CSS braces balanced", css.count("{") == css.count("}"), f"{css.count('{')} vs {css.count('}')}")

status, js = get_html("/static/js/main.js")
check("JS loads", status == 200)
check("JS persists the theme choice", "ed_site_theme" in js)

# ------------------------------------------------------------ validation ----
email = f"user.{STAMP}@example.com"

s, d = request(
    "/api/signup",
    "POST",
    {"name": "A", "age": "9", "email": "a@b.com", "password": "123", "confirm": "123"},
)
check("signup rejects weak input", s == 400, f"status={s}")

s, d = request(
    "/api/signup",
    "POST",
    {"name": "Weird", "age": 25, "email": "not-an-email", "password": "secret123", "confirm": "secret123"},
)
check("signup survives integer age (no 500)", s != 500, f"status={s} {d}")

# --------------------------------------------------------------- signup -----
s, d = request(
    "/api/signup",
    "POST",
    {"name": "Test User", "age": 25, "email": email, "password": "secret123", "confirm": "secret123"},
)
check("signup succeeds", s == 200 and d and d.get("ok"), f"status={s} {d}")

s, d = request(
    "/api/signup",
    "POST",
    {"name": "Test User", "age": 25, "email": email, "password": "secret123", "confirm": "secret123"},
)
check("duplicate email rejected (unique by email)", s == 409, f"status={s}")

# ---------------------------------------------------------------- login -----
s, d = request("/api/login", "POST", {"email": email, "password": "wrong"})
check("wrong password rejected", s == 401, f"status={s}")

s, d = request("/api/login", "POST", {"email": email, "password": "secret123"})
check("login succeeds", s == 200 and d and d.get("ok"), f"status={s} {d}")
check("regular user is not admin", d and d.get("is_admin") is False, f"{d}")

s, d = request("/api/admin/bookings")
check("non-admin blocked from admin API", s == 403, f"status={s}")

s, d = request("/api/status")
check("status endpoint works", s == 200, f"status={s}")

# ------------------------------------------------------------- packages -----
s, d = request("/api/packages")
pkgs = (d or {}).get("packages") if isinstance(d, dict) else d
if not isinstance(pkgs, list):
    pkgs = d if isinstance(d, list) else []
check("packages load", s == 200 and len(pkgs) >= 5, f"count={len(pkgs)}")
pkg_id = pkgs[0]["id"] if pkgs else 1

# -------------------------------------------------------------- booking -----
s, d = request(
    "/api/bookings",
    "POST",
    {"package_id": pkg_id, "travel_date": "2000-01-01", "males": 1, "females": 0, "children": 0},
)
check("past travel date rejected", s == 400, f"status={s}")

s, d = request(
    "/api/bookings",
    "POST",
    {"package_id": pkg_id, "travel_date": "2026-12-25", "males": 2, "females": 1, "children": 1},
)
booking = (d or {}).get("booking") or d or {}
booking_id = booking.get("id")
check("booking created", s == 200 and booking_id, f"status={s} {d}")
check("booking has a confirmation code", bool(booking.get("code")), f"{booking}")

s, d = request("/api/bookings/me")
my = (d or {}).get("bookings") if isinstance(d, dict) else d
check("my bookings listed", s == 200 and isinstance(my, list) and len(my) >= 1, f"status={s}")

if booking_id:
    s, d = request(f"/api/bookings/{booking_id}", "DELETE")
    check("booking cancelled", s == 200, f"status={s}")

# --------------------------------------------------------------- chatbot -----
s, d = request("/api/chat", "POST", {"message": "what is the cheapest package?"})
check("chatbot answers", s == 200 and (d or {}).get("reply"), f"status={s}")

s, d = request("/api/chat", "POST", {"message": 12345})
check("chatbot survives non-string message", s == 200, f"status={s}")

s, d = request("/api/chat", "POST", {"message": ""})
check("chatbot handles empty message", s == 200, f"status={s}")

# ----------------------------------------------------------------- admin -----
request("/api/logout", "POST")
JAR.clear()

s, d = request(
    "/api/signup",
    "POST",
    {"name": "Admin Tester", "age": 30, "email": ADMIN_EMAIL, "password": "secret123", "confirm": "secret123"},
)
if s == 409:  # already seeded from a previous run
    s, d = request("/api/login", "POST", {"email": ADMIN_EMAIL, "password": "secret123"})
check("admin signs in", s == 200, f"status={s} {d}")
check("whitelisted email gets is_admin=true", d and d.get("is_admin") is True, f"{d}")

s, html = get_html("/admin")
check("admin panel page loads", s == 200 and 'id="themeBtn"' in html, f"status={s}")

s, d = request("/api/admin/bookings")
check("admin can read all bookings", s == 200, f"status={s}")

s, d = request(
    "/api/admin/packages",
    "POST",
    {
        "name": f"Temp Tour {STAMP}",
        "location": "Nowhere",
        "country": "India",
        "duration": "2 Days / 1 Night",
        "price": 999,
        "description": "A short throwaway package created by the smoke test.",
        "emoji": "🧳",
        "best_time": "Anytime",
    },
)
new_id = (d or {}).get("id") or ((d or {}).get("package") or {}).get("id")
check("admin adds package", s == 200 and new_id, f"status={s} {d}")

if new_id:
    s, d = request(f"/api/admin/packages/{new_id}", "DELETE")
    check("admin deletes package", s == 200, f"status={s}")

# ---------------------------------------------------------------- logout -----
s, d = request("/api/logout", "POST")
check("logout works", s == 200, f"status={s}")
s, d = request("/api/bookings/me")
check("session cleared after logout", s == 401, f"status={s}")

# --------------------------------------------------------------- report -----
failed = [r for r in RESULTS if not r[0]]
for ok, name, detail in RESULTS:
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  -> {detail}" if not ok else ""))

print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} passed")
print("FAILURES PRESENT" if failed else "ALL GREEN")
sys.exit(1 if failed else 0)
