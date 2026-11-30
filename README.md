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

---

## 🚀 Run it

```bash
cd explore-duniya-2.0
pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5000** → the database file `explore_duniya.db` and all 8 packages
are created automatically the first time.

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
├── .env              secrets (not committed)
├── requirements.txt
├── templates/        base, index, packages, bookings, login, signup, admin, forbidden
└── static/
    ├── css/style.css   theme, animations, floating objects
    └── js/
        ├── main.js     reveal, counters, booking modal, auth, admin CRUD, confetti, toasts
        └── chatbot.js  chat widget + typing indicator + quick replies
```

---

## 🔌 API endpoints

| Method | Route | Purpose |
|---|---|---|
| POST | `/api/signup` | create account (email must be unique) |
| POST | `/api/login` | login (returns `is_admin` if whitelisted) |
| POST | `/api/logout` | logout |
| GET | `/api/status` | session + SMTP status |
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
