# Explore Duniya 2.0 🧳🌍

A full **tour-package booking website** — the successor to your 12th-grade Tkinter + MySQL
project. Same core idea, rebuilt as a real web app with a light-gradient look, floating
travel objects, smooth animations, an **AI travel buddy** and **email receipts**.

---

## ✨ What's new vs 1.0

| v1.0 (desktop) | v2.0 (website) |
|---|---|
| Tkinter GUI | Full responsive website (Flask + HTML/CSS/JS) |
| MySQL (you had to create tables) | **SQLite — tables & 8 packages auto-created on first run** |
| Separate **Admin Login** page | **Gone.** Admin is an *email whitelist* — log in normally and the Admin menu appears |
| Passwords in plain text | **PBKDF2-hashed** passwords |
| Duplicate canvas bug, 6× `tk.Tk()` | Clean single-page-app style UI |
| — | **AI travel buddy** chatbot (rule-based, reads live DB data) |
| — | Animated gradient blobs, floating ✈️🌴🎈 objects, reveal-on-scroll, card lift, confetti, toast popups |
| — | **Light by default + one-click dark/light toggle** (remembered per visitor) |
| — | **Installable app shell at `/app`** — phone-style UI with tab bar, sheet booking and its own theme switch |

---

## 🚀 Run it

```bash
cd explore-duniya-2.0
pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5000** → the database file `explore_duniya.db` and all 8 packages
are created automatically the first time.

| URL | What it is |
|---|---|
| `http://127.0.0.1:5000/` | the full website |
| `http://127.0.0.1:5000/app` | the app-style shell (open it in a phone / "Add to Home Screen") |

---

## 🌓 Light / dark theme

The site is **light by default**. The round button in the navbar (top right) flips it to
dark and back — the icon animates, the choice is saved to `localStorage`
(`ed_site_theme`) and applied before the first paint, so there is no white flash on
reload. The `/app` shell has its own equivalent button (`ed_theme`).

---

## 🔑 Admin access (no separate login)

Admin rights are given by **email whitelist** in `.env`:

```env
ADMIN_EMAILS=yourmail@gmail.com, someoneelse@gmail.com
```

Sign up / log in with a listed email → the **🛠️ Admin** menu appears in the navbar, where you can:

- ➕ Add packages · 🗑️ Delete packages
- 📅 See every booking across all users (and cancel any)
- 👥 See every registered user

## ✉️ Email receipts

The site **always works**, with or without SMTP.

1. **Until you give me the credentials:** bookings show a *simulated* receipt
   (`mode: simulated`), clearly labelled in the UI and toast.
2. **When you're ready:** fill these into `.env` → real receipts are emailed to the
   traveller's registered email.

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-sender@gmail.com
SMTP_PASSWORD=your-16-char-app-password
```

The **recipient** is always the email the user registered with on the website — it's
shown in the booking dialog and in every confirmation toast.

---

## 🗂️ Project layout

```
explore-duniya-2.0/
├── app.py            Flask routes + JSON APIs
├── config.py         admin whitelist, SMTP settings
├── db.py             SQLite schema, auto-seed, password hashing
├── mailer.py         real SMTP receipts + simulated fallback
├── chatbot.py        rule-based AI travel buddy (reads live DB)
├── schema.sql        MySQL DDL if you ever switch back
├── make_icons.py     regenerates the PWA icons in static/icons/
├── .env              secrets (not committed)
├── requirements.txt
├── templates/        base, index, packages, bookings, login, signup, admin,
│                     forbidden, app (phone-style shell)
├── static/
│   ├── css/style.css   website theme (light/dark) + animations, floating objects
│   ├── css/app.css     app-shell theme (light/dark), motion only — no objects
│   ├── js/main.js      reveal, counters, booking modal, auth, admin CRUD, theme, toasts
│   ├── js/chatbot.js   chat widget + typing indicator + quick replies
│   ├── js/app.js        tab navigation, sheets, theme, booking + chat for /app
│   ├── sw.js            service worker (offline shell for /app)
│   ├── manifest.webmanifest
│   └── icons/           PWA icons (192, 512, maskable, apple-touch)
├── test_app.py         app-shell + website regression tests (needs the server on :5000)
└── tests/test_flow.py  full API flow tests against a throwaway server/DB
```

---

## 🧪 Tests

```bash
# 1) app shell + website regression  (run while `python app.py` is up on :5000)
python test_app.py

# 2) full flow against an isolated server + throwaway database
$env:ADMIN_EMAILS="admin.test@example.com"   # PowerShell
python -c "import app; app.app.run(port=5001)"
python tests/test_flow.py http://127.0.0.1:5001
```

`tests/test_flow.py` never touches your real database — point it at a server started
with a different `DATABASE_PATH`.

---

## 🔌 API endpoints

| Method | Route | Purpose |
|---|---|---|
| GET | `/` `/packages` `/bookings` `/admin` `/app` | pages |
| POST | `/api/signup` | create account (email must be unique) |
| POST | `/api/login` | login (returns `is_admin` if whitelisted) |
| POST | `/api/logout` | logout |
| GET | `/api/status` | session + SMTP status |
| GET | `/api/packages` | all packages |
| GET | `/api/bookings/me` | the logged-in user's trips |
| POST | `/api/bookings` | create booking (sends receipt) |
| DELETE | `/api/bookings/<id>` | cancel a booking |
| POST | `/api/admin/packages` | add package (admin only) |
| DELETE | `/api/admin/packages/<id>` | remove package (admin only) |
| GET | `/api/admin/bookings` | all bookings (admin only) |
| POST | `/api/chat` | AI travel buddy |

---

## 🤖 What can the chatbot do?

Ask it things like:

- `"show me packages"` · `"price of ladakh"` · `"best time to visit kashmir"`
- `"how do I book?"` · `"cancel my booking"` · `"my bookings"` *(works when logged in)*
- `"suggest for family"` · `"honeymoon packages"` · `"international tours"`
- `"do you give discounts"` · `"how do payments work"` · `"contact support"`

It pulls real prices/destinations straight from the database, so answers are never stale.
