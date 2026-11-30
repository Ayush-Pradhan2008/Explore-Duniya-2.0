"""Explore Duniya AI travel buddy - a rule-based, DB-aware chatbot.

No API key needed. It answers using the LIVE packages / bookings tables so
prices, availability and destinations are always correct.
"""

import difflib
import re
import sqlite3
from datetime import datetime

WELCOME_CAPS = """I can help you with:
  • Finding packages & destinations
  • Prices, duration & best time to travel
  • How to book / cancel a trip
  • Your bookings (if you're logged in)
  • Family / couple / solo suggestions
  • Contact & support

Try: "show me packages", "price of ladakh" or "cancel my booking"."""


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _packages(db) -> list[sqlite3.Row]:
    return db.execute("SELECT * FROM packages ORDER BY price_per_person ASC").fetchall()


def _find_package(text: str, db):
    """Fuzzy-match a package name or destination inside the message."""
    rows = _packages(db)
    clean = re.sub(r"[^a-z\s]", " ", text.lower())
    clean = re.sub(r"\s+", " ", clean).strip()
    tokens = set(clean.split())

    best, best_score = None, 0.0
    for row in rows:
        words = {w for w in re.findall(r"[a-z]+", (row["name"] + " " + row["location"]).lower())}
        words -= {"and", "the", "of", "to", "in", "days", "nights"}
        overlap = tokens & words
        if not overlap:
            continue
        score = len(overlap) / max(len(words), 1)
        name_l = row["name"].lower()
        if name_l in clean:
            score += 1.0
        if score > best_score:
            best, best_score = row, score
    if best is None:
        close = difflib.get_close_matches(clean, [r["name"].lower() for r in rows], n=1, cutoff=0.55)
        if close:
            target = close[0]
            best = next(r for r in rows if r["name"].lower() == target)
    return best


def _rupees(n) -> str:
    return f"Rs.{int(n):,}"


def _package_line(row) -> str:
    return (f"• {row['emoji']} {row['name']} - {row['location']}\n"
            f"   {_rupees(row['price_per_person'])} / person | {row['duration']}")


# --------------------------------------------------------------------------
# intent table - ordered from most specific to most generic
# --------------------------------------------------------------------------
GREET = re.compile(r"\b(hi|hello|hey|yo|namaste|namaskar|hola|good (morning|evening|afternoon))\b")
THANKS = re.compile(r"\b(thank|thanks|thx|shukriya|dhanyavaad)\b")
SHOW_PACKAGES = re.compile(
    r"\b(packages?|tours?|trips?|destinations?|itineraries|where can i go|show me|list)\b")
PRICE = re.compile(r"\b(price|cost|rate|charge|fee|kitna|budget|afford|expensive|cheap)\b")
DURATION = re.compile(r"\b(duration|how long|days|nights|itinerary|schedule)\b")
BEST_TIME = re.compile(r"\b(best time|when (should|to)|season|weather|climate|when to visit|monsoon|winter|summer)\b")
BOOK = re.compile(r"\b(booking|bookings|book a|how (do|can) i book|reserve|registration|make a trip)\b")
CANCEL = re.compile(r"\b(cancel(?:ing|led|lation)?|refund|reschedule|change (my|the) (date|trip))\b")
MY_BOOKINGS = re.compile(r"\b(my (bookings?|trips?|trip|reservation)|booking status|trips? booked)\b")
PAYMENT = re.compile(r"\b(pay|payment|upi|card|cash|advance|invoice|money|money back)\b")
EMAIL = re.compile(r"\b(mail|email|e-mail|receipt|confirmation|otp|inbox|smtp)\b")
CONTACT = re.compile(r"\b(contact|support|help desk|call|phone|number|reach you|customer care|whatsapp)\b")
ADMIN = re.compile(r"\b(admin|administrator|dashboard|staff|owner|add package|manage)\b")
FAMILY = re.compile(r"\b(family|kids|children|parents|senior)\b")
COUPLE = re.compile(r"\b(couple|honeymoon|romantic|partner|wife|husband)\b")
SOLO = re.compile(r"\b(solo|alone|single|friends?|buddies|group)\b")
INTERNATIONAL = re.compile(r"\b(international|abroad|foreign|visa|flight|overseas|bali|swiss|europe)\b")
DISCOUNT = re.compile(r"\b(discounts?|offers?|coupons?|deals?|promos?|sales?|cheaper)\b")
HELP = re.compile(r"\b(help|what can you do|commands?|options?|menu|capabilities|who are you|your name)\b")
LOGIN = re.compile(r"\b(login|log in|signin|sign in|register|create account|account)\b")


def _short_list(rows, limit=6) -> str:
    return "\n".join(_package_line(r) for r in rows[:limit])


# --------------------------------------------------------------------------
# main entry point
# --------------------------------------------------------------------------
def respond(message: str, user=None, db=None) -> dict:
    text = (message or "").strip()
    q = text.lower()

    if not text:
        return _out("Tell me where you'd like to go! 🌍", ["Show packages", "Best time to travel"])

    # ---- 1. small talk -----------------------------------------------------
    if GREET.search(q):
        who = f" {user['name'].split()[0]}" if user else ""
        return _out(
            f"Namaste{who}! 👋 I'm the Explore Duniya travel buddy.\n\n"
            "Where are we heading? Ask me about packages, prices or your bookings.",
            ["Show packages", "Price of Kashmir", "My bookings"],
        )

    if THANKS.search(q):
        return _out("Anytime! ✈️ Anything else you'd like to plan?", ["Show packages", "Contact support"])

    # ---- 2. things that need real data ------------------------------------
    if CANCEL.search(q):
        if not user:
            return _out(
                "Cancelling needs your account so we only touch bookings tied to "
                "your email. Log in, then head to **My Bookings** and hit Cancel. 🔒",
                ["Log in", "Show packages"],
            )
        return _out(
            "Easy - open **My Bookings**, pick the trip and press **Cancel Booking**. "
            "It's deleted instantly and you get a mail about it.\n\n"
            "Want me to list your current bookings first?",
            ["My bookings", "Contact support"],
        )

    if MY_BOOKINGS.search(q):
        if not user:
            return _out(
                "Log in first and I'll pull up every trip booked against your email. "
                "Your email is your unique ID - one account, one history. 🔑",
                ["Log in", "Show packages"],
            )
        rows = db.execute(
            """SELECT b.code, b.travel_date, b.total_travellers, b.total_cost, b.status,
                      p.name, p.emoji
                 FROM bookings b JOIN packages p ON p.id = b.package_id
                WHERE b.user_id = ? ORDER BY b.created_at DESC""",
            (user["id"],),
        ).fetchall()
        if not rows:
            return _out(
                "No trips booked yet under your email. Pick a destination and I'll walk "
                "you through it in 30 seconds. 🧳",
                ["Show packages", "Suggest for family"],
            )
        body = "\n".join(
            f"• {r['emoji']} {r['name']} - ref {r['code']}\n"
            f"   {r['travel_date']} | {r['total_travellers']} travellers | "
            f"{_rupees(r['total_cost'])} | {r['status'].title()}"
            for r in rows
        )
        return _out(f"Here are your trips, {user['name'].split()[0]}:\n\n{body}",
                    ["Cancel a booking", "Show packages"])

    if PAYMENT.search(q):
        return _out(
            "💳 Payments are collected offline after you book (UPI / card / cash - your "
            "choice). The app confirms your seat instantly and mails the receipt to your "
            "registered email; pay whenever convenient before the travel date.",
            ["Show packages", "Email receipt?"],
        )

    if EMAIL.search(q):
        return _out(
            "📧 Every booking sends a styled receipt to the email on your account - that "
            "same email is your unique identity across the site. You can also see every "
            "booking anytime on **My Bookings**.",
            ["Show packages", "My bookings"],
        )

    if ADMIN.search(q):
        return _out(
            "🛠️ There is no separate admin login any more. Admin rights are given by "
            "email: log in normally with a whitelisted email and the **Admin** menu "
            "appears automatically - from there you can add/remove packages, see all "
            "bookings and all users.",
            ["Show packages", "Contact support"],
        )

    if CONTACT.search(q):
        return _out(
            "📞 Reach us any time:\n"
            "   Email  - support@exploreduniya.com\n"
            "   Phone  - +91 98765 43210 (9 AM - 9 PM IST)\n"
            "   Office - Explore Duniya, Bhubaneswar, Odisha\n\n"
            "Or drop your question right here - I'm always on. 🙂",
            ["Show packages", "My bookings"],
        )

    # ---- 3. suggestions / personas ---------------------------------------
    if FAMILY.search(q):
        rows = db.execute(
            "SELECT * FROM packages WHERE country='India' ORDER BY price_per_person LIMIT 3"
        ).fetchall()
        return _out(
            "👨‍👩‍👧 For families I'd start with these (easy travel, comfortable stays):\n\n"
            + _short_list(rows)
            + "\n\nAll of them include transfers and daily meals.",
            ["Kerala details", "How do I book?"],
        )

    if COUPLE.search(q):
        rows = db.execute("SELECT * FROM packages WHERE name IN ('Kashmir Paradise','Bali Bliss','Rajasthan Royal Trail')").fetchall()
        return _out(
            "❤️ Honeymoon-ish picks:\n\n"
            + _short_list(rows)
            + "\n\nTell me your dates and I'll point you to the booking form.",
            ["Bali details", "How do I book?"],
        )

    if SOLO.search(q) and not BOOK.search(q):
        rows = db.execute("SELECT * FROM packages WHERE country='India' ORDER BY id DESC LIMIT 3").fetchall()
        return _out(
            "🎒 Great for solo / friend trips:\n\n" + _short_list(rows),
            ["Ladakh details", "Price of Goa"],
        )

    if INTERNATIONAL.search(q) and not PRICE.search(q):
        rows = db.execute("SELECT * FROM packages WHERE country='International'").fetchall()
        return _out(
            "🌍 International packages right now:\n\n"
            + _short_list(rows)
            + "\n\n(Flights are not included - visas are your responsibility.)",
            ["Price of Bali", "How do I book?"],
        )

    if DISCOUNT.search(q):
        return _out(
            "🏷️ No coupon needed - group pricing is automatic: the more travellers you "
            "add, the lower the per-person total works out. Kids under 5 travel free "
            "on most India packages.",
            ["Show packages", "How do I book?"],
        )

    # ---- 4. package-aware questions --------------------------------------
    pkg = _find_package(q, db) if db else None

    if PRICE.search(q):
        if pkg:
            return _out(
                f"{pkg['emoji']} **{pkg['name']}** - {_rupees(pkg['price_per_person'])} per person.\n"
                f"   {pkg['duration']} | {pkg['location']}\n\n"
                f"That covers stays, transfers and meals as per the itinerary. "
                f"Add travellers on the booking form to see your total.",
                ["Book this", "Show all packages"],
            )
        rows = _packages(db)
        return _out(
            "Here's the full price list, cheapest first:\n\n"
            + _short_list(rows, 8)
            + "\n\nAsk me \"price of <destination>\" for a specific one.",
            ["Book a package", "Best time to travel"],
        )

    if DURATION.search(q):
        if pkg:
            return _out(
                f"{pkg['emoji']} **{pkg['name']}** runs for **{pkg['duration']}**.\n"
                f"   {pkg['description']}",
                ["Price?", "Book this"],
            )
        rows = _packages(db)
        return _out("Trip lengths:\n\n" + "\n".join(
            f"• {r['emoji']} {r['name']} - {r['duration']}" for r in rows), ["Show packages"])

    if BEST_TIME.search(q):
        if pkg:
            return _out(
                f"🗓️ Best time for **{pkg['name']}**: {pkg['best_time'] or 'year round'}.\n"
                f"   {pkg['location']}",
                ["Price?", "Book this"],
            )
        return _out(
            "🗓️ Quick season guide:\n"
            "   • Himalayas (Kashmir, Ladakh, Manali) - Apr to Oct, snow in Dec-Feb\n"
            "   • Rajasthan & Kerala - Oct to Mar\n"
            "   • Goa - Nov to Feb\n"
            "   • Bali - Apr to Oct (dry season)\n"
            "   • Switzerland - Jun to Sep\n\n"
            "Which one are you leaning towards?",
            ["Show packages", "Price of Kashmir"],
        )

    if SHOW_PACKAGES.search(q) and not PRICE.search(q):
        rows = _packages(db)
        return _out(
            f"Here are all {len(rows)} packages, cheapest first:\n\n" + _short_list(rows, 8)
            + "\n\nTap a card on the **Destinations** page to book.",
            ["How do I book?", "Best time to travel"],
        )

    if BOOK.search(q):
        if not user:
            return _out(
                "Three quick steps:\n"
                "1️⃣  **Sign up** with your email (it becomes your unique ID)\n"
                "2️⃣  **Login** and open **Destinations** → pick a package\n"
                "3️⃣  Choose dates + travellers → **Confirm Booking**\n\n"
                "Your receipt lands in your inbox instantly. Want to create an account?",
                ["Take me to sign up", "Show packages"],
            )
        return _out(
            "You're already logged in 🎉\n\n"
            "Just open **Destinations**, tap **Book Now** on a card, pick your travel "
            "date and how many of you are coming - I'll handle the receipt.",
            ["Show packages", "My bookings"],
        )

    if LOGIN.search(q) and not BOOK.search(q):
        return _out(
            "Head to the **Login** page - your email is the only unique key we use, so "
            "one email = one account = one booking history. 🔑",
            ["Show packages", "Sign up"],
        )

    # ---- 5. generic help ---------------------------------------------------
    if HELP.search(q):
        return _out("Here's what I can do for you:\n\n" + WELCOME_CAPS,
                    ["Show packages", "My bookings", "Contact support"])

    # ---- 6. do we at least recognise a destination? ------------------------
    if pkg:
        return _out(
            f"{pkg['emoji']} **{pkg['name']}** - {pkg['location']}\n"
            f"   {pkg['duration']} | {_rupees(pkg['price_per_person'])} / person | "
            f"best time: {pkg['best_time'] or 'year round'}\n\n"
            f"{pkg['description']}",
            ["Price?", "Book this", "Show packages"],
        )

    # ---- 7. fallback -------------------------------------------------------
    return _out(
        "Hmm, that one's outside my travel manual 🤔. I'm best at:\n\n" + WELCOME_CAPS,
        ["Show packages", "Price of Ladakh", "Contact support"],
    )


def _out(reply: str, chips: list[str] | None = None) -> dict:
    return {"reply": reply, "chips": chips or []}
