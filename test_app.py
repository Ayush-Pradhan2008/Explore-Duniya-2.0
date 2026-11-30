"""End-to-end tests for the Explore Duniya app shell."""

import json
import re
import subprocess
import sys
import time

import urllib.error
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:5000"
ROOT = Path(__file__).resolve().parent
results = []

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def check(name, ok, detail=""):
    results.append((name, "OK" if ok else "FAIL", detail))


class Client:
    """urllib wrapper with a cookie jar + CSRF header."""

    def __init__(self):
        self.jar = urllib.request.HTTPCookieProcessor()
        self.op = urllib.request.build_opener(self.jar)
        self.csrf = ""

    def get(self, path):
        r = self.op.open(BASE + path, timeout=10)
        body = r.read().decode("utf-8", "replace")
        if not self.csrf:
            m = re.search(r'name="csrf-token" content="([^"]+)"', body)
            if m:
                self.csrf = m.group(1)
        return r.status, body

    def json(self, path, method="GET", payload=None):
        data = None
        headers = {"X-CSRF-Token": self.csrf}
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
        try:
            r = self.op.open(req, timeout=15)
            return r.status, json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
            try:
                return e.code, json.loads(raw)
            except Exception:
                return e.code, {"error": raw[:120]}


c = Client()

# ---------------------------------------------------------------- 1. pages
for path in ["/", "/packages", "/app"]:
    try:
        st, body = c.get(path)
        check(f"GET {path}", st == 200, f"{st}, {len(body)} bytes")
        if path == "/app":
            for marker in ["id=\"tabbar\"", "id=\"themeBtn\"", "manifest.webmanifest", "id=\"bookSheet\"", "data-theme"]:
                check(f"  app contains {marker}", marker in body)
    except Exception as e:
        check(f"GET {path}", False, str(e))

# ------------------------------------------------- 2. static assets served
for asset in [
    "/static/css/app.css",
    "/static/js/app.js",
    "/static/sw.js",
    "/static/manifest.webmanifest",
    "/static/icons/icon-192.png",
    "/static/icons/icon-512.png",
    "/static/icons/icon-maskable-512.png",
]:
    try:
        st, _ = c.get(asset)
        check(f"GET {asset}", st == 200, str(st))
    except Exception as e:
        check(f"GET {asset}", False, str(e))

# ------------------------------------------------------- 3. manifest valid
try:
    _, man = c.get("/static/manifest.webmanifest")
    m = json.loads(man)
    check("manifest start_url", m.get("start_url") == "/app", m.get("start_url"))
    check("manifest display", m.get("display") == "standalone", m.get("display"))
    check("manifest theme light", m.get("background_color") == "#ffffff", m.get("background_color"))
    check("manifest has icons", len(m.get("icons", [])) >= 3, f"{len(m.get('icons', []))} icons")
except Exception as e:
    check("manifest parse", False, str(e))

# ------------------------------------------ 4. JS parses (if node present)
for js in ["static/js/app.js", "static/js/main.js", "static/js/chatbot.js", "static/sw.js"]:
    try:
        r = subprocess.run(["node", "--check", str(ROOT / js)], capture_output=True, timeout=30)
        check(f"node --check {js}", r.returncode == 0, (r.stderr.decode()[:160] or "clean"))
    except FileNotFoundError:
        check(f"node --check {js}", True, "skipped (node not installed)")

# -------------------------------------- 5. NO emoji/objects in app shell
def has_emoji(text):
    found = []
    for ch in text:
        o = ord(ch)
        if 0x1F000 <= o <= 0x1FAFF or 0x2600 <= o <= 0x27BF or o in (0x2B50, 0x2705, 0x274C):
            found.append(ch)
    return found


for f in ["templates/app.html", "static/css/app.css", "static/js/app.js"]:
    txt = (ROOT / f).read_text(encoding="utf-8")
    bad = has_emoji(txt)
    check(f"no emoji objects in {f}", not bad, f"found {set(bad)}" if bad else "clean")

# ------------------------------------------------------- 6. theme toggle
css = (ROOT / "static/css/app.css").read_text(encoding="utf-8")
check("light default theme", ':root{' in css and '[data-theme="dark"]' in css, "light root + dark override")
check("dark theme has vars", css.count('--') > 200, "CSS variables wired")
js = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
check("theme persisted", "localStorage.setItem" in js and '"ed_theme"' in js, "saved to localStorage")
check("theme toggle handler", "themeBtn.addEventListener" in js, "click handler present")

# ------------------------------------------------------- 7. API packages
st, data = c.json("/api/packages")
check("GET /api/packages", st == 200 and data.get("ok"), f"{len(data.get('packages', []))} packages")

# ------------------------------------------------- 8. guest cannot book
st, data = c.json("/api/bookings", "POST", {
    "package_id": 1, "travel_date": "2027-06-01", "males": 1, "females": 0, "children": 0})
check("guest booking rejected", st == 401, f"HTTP {st}")

st, data = c.json("/api/bookings/me")
check("guest trips rejected", st == 401, f"HTTP {st}")

# ------------------------------------------------------ 9. full auth flow
email = f"app.test.{int(time.time())}@example.com"
st, data = c.json("/api/signup", "POST", {
    "name": "App Tester", "age": "21", "email": email,
    "password": "secret123", "confirm": "secret123"})
check("signup", st == 200 and data.get("ok"), data.get("email", data.get("error", "")))

st, data = c.json("/api/login", "POST", {"email": email, "password": "wrong"})
check("wrong password rejected", st == 401, f"HTTP {st}")

st, data = c.json("/api/login", "POST", {"email": email, "password": "secret123"})
check("login", st == 200 and data.get("ok"), f"is_admin={data.get('is_admin')}")

# ------------------------------------------------------- 10. booking flow
st, data = c.json("/api/bookings", "POST", {
    "package_id": 3, "travel_date": "2027-09-10", "males": 2, "females": 1, "children": 1})
code = data.get("booking", {}).get("code", "")
check("create booking", st == 200 and data.get("ok"), f"{code} total={data.get('booking', {}).get('total')}")
check("receipt mode reported", "mode" in data.get("email", {}), data.get("email", {}).get("mode", ""))

st, data = c.json("/api/bookings/me")
mine = data.get("bookings", [])
check("trips list after booking", st == 200 and len(mine) == 1, f"{len(mine)} trips")
check("trip payload complete", mine and all(k in mine[0] for k in
      ("code", "package_name", "travel_date", "total_cost", "status", "email_status")),
      str(list(mine[0].keys())[:6]) if mine else "empty")

st, data = c.json(f"/api/bookings/{mine[0]['id']}", "DELETE")
check("cancel booking", st == 200 and data.get("ok"), data.get("message", ""))

st, data = c.json("/api/bookings/me")
check("trips list empty after cancel", data.get("bookings") == [], f"{len(data.get('bookings', []))} left")

# ------------------------------------------------------- 11. app chatbot
for q, expect in [("show me packages", "Ladakh"), ("price of kerala", "15,499"),
                  ("best time for goa", "Nov - Feb"), ("how do i book", "Destinations"),
                  ("xyz", "travel manual")]:
    st, data = c.json("/api/chat", "POST", {"message": q})
    ok = st == 200 and data.get("ok") and expect.lower() in data.get("reply", "").lower()
    check(f"chat: {q}", ok, data.get("reply", "")[:60].replace("\n", " "))

# ------------------------------------------------ 12. website regression
for path in ["/", "/packages", "/login", "/signup"]:
    try:
        st, _ = c.get(path)
        check(f"website {path} still works", st == 200, str(st))
    except Exception as e:
        check(f"website {path} still works", False, str(e))

# ------------------------------------------------------------ report
w = max(len(n) for n, _, _ in results)
for n, p, d in results:
    print(f"{'OK  ' if p == 'OK' else 'FAIL'} {n.ljust(w)}  {d}")

failed = [x for x in results if x[1] == "FAIL"]
print(f"\n=== {len(results) - len(failed)}/{len(results)} passed ===")
sys.exit(1 if failed else 0)
