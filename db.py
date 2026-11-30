"""Database layer for Explore Duniya 2.0 (SQLite - zero setup, auto-seeded)."""

import hashlib
import os
import secrets
import sqlite3

import config

# --------------------------------------------------------------------------
# SCHEMA (SQLite flavour)
# --------------------------------------------------------------------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL,
    age        INTEGER,
    email      TEXT    NOT NULL UNIQUE,
    password   TEXT    NOT NULL,
    created_at TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS packages (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL UNIQUE,
    location        TEXT    NOT NULL,
    country         TEXT    NOT NULL DEFAULT 'India',
    duration        TEXT    NOT NULL,
    price_per_person INTEGER NOT NULL,
    emoji           TEXT    NOT NULL DEFAULT '🧳',
    theme           INTEGER NOT NULL DEFAULT 0,
    best_time       TEXT,
    description     TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS bookings (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    code             TEXT    NOT NULL UNIQUE,
    user_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    package_id       INTEGER NOT NULL REFERENCES packages(id) ON DELETE CASCADE,
    travel_date      TEXT    NOT NULL,
    males            INTEGER NOT NULL DEFAULT 0,
    females          INTEGER NOT NULL DEFAULT 0,
    children         INTEGER NOT NULL DEFAULT 0,
    total_travellers INTEGER NOT NULL,
    total_cost       INTEGER NOT NULL,
    status           TEXT    NOT NULL DEFAULT 'confirmed',
    email_status     TEXT    NOT NULL DEFAULT 'pending',
    created_at       TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE INDEX IF NOT EXISTS idx_bookings_user ON bookings(user_id);
"""

# --------------------------------------------------------------------------
# SEED DATA - 8 ready-to-sell tour packages
# --------------------------------------------------------------------------
SEED_PACKAGES = [
    ("Kashmir Paradise", "Srinagar · Gulmarg · Pahalgam", "India", "6 Days / 5 Nights", 18999,
     "🏔️", 0, "Apr - Oct",
     "Shikara rides on Dal Lake, gondola ride in Gulmarg and saffron sunsets in Pahalgam. "
     "Includes houseboat stay, all transfers and daily breakfast + dinner."),
    ("Kerala Backwater Bliss", "Alleppey · Munnar · Kochi", "India", "5 Days / 4 Nights", 15499,
     "🛶", 1, "Sep - Mar",
     "A private houseboat through the backwaters, tea gardens of Munnar and a Kathakali "
     "evening in Fort Kochi. Perfect first trip for families."),
    ("Rajasthan Royal Trail", "Jaipur · Jodhpur · Udaipur", "India", "7 Days / 6 Nights", 21999,
     "🏰", 2, "Oct - Mar",
     "Amber Fort, Mehrangarh, Lake Pichola boat ride and a desert camp night with folk "
     "music under the stars."),
    ("Ladakh Adventure", "Leh · Nubra · Pangong", "India", "8 Days / 7 Nights", 27499,
     "🏍️", 3, "Jun - Sep",
     "High-altitude roads, the double-humped camel of Hunder, Pangong Tso and monastery "
     "mornings. Includes inner line permits and oxygen support."),
    ("Goa Beach Escape", "North Goa · South Goa", "India", "4 Days / 3 Nights", 11999,
     "🏖️", 4, "Nov - Feb",
     "Beach shacks, a sunset cruise, snorkelling at Grande Island and a scooter day trip "
     "to the south's quiet beaches."),
    ("Manali Snow Circuit", "Manali · Solang · Kheerganga", "India", "5 Days / 4 Nights", 13999,
     "⛷️", 5, "Dec - Mar",
     "Snow at Solang Valley, the hot springs of Kheerganga and cafe hopping in Old Manali. "
     "Winter jackets included."),
    ("Bali Bliss", "Ubud · Seminyak · Nusa Penida", "International", "6 Days / 5 Nights", 54999,
     "🌴", 1, "Apr - Oct",
     "Rice terraces, temple sunsets, a private pool villa and a fast-boat day to Nusa "
     "Penida's Kelingking Beach. Flights not included."),
    ("Swiss Splash", "Zurich · Interlaken · Lucerne", "International", "7 Days / 6 Nights", 124999,
     "🚂", 0, "Jun - Sep",
     "Jungfraujoch 'Top of Europe', Lake Lucerne cruise and an Swiss Travel Pass so you "
     "can ride every mountain train you like. Flights not included."),
]

PASSWORD_ITERATIONS = 390_000


# --------------------------------------------------------------------------
# Connection helpers
# --------------------------------------------------------------------------
def connect(path: str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(path or config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db() -> sqlite3.Connection:
    """Per-request connection stored on the Flask app context."""
    from flask import g

    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(_exc=None):
    from flask import g

    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


# --------------------------------------------------------------------------
# Passwords (never stored in plain text - unlike v1.0 :)
# --------------------------------------------------------------------------
def hash_password(password: str, iterations: int = PASSWORD_ITERATIONS) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
    return f"pbkdf2_sha256${iterations}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _algo, iterations, salt, digest = stored.split("$")
        candidate = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iterations)
        )
        return secrets.compare_digest(candidate.hex(), digest)
    except (ValueError, AttributeError):
        return False


# --------------------------------------------------------------------------
# Bootstrap: create tables + seed packages on first run
# --------------------------------------------------------------------------
def init_db(app=None) -> None:
    if app is not None:
        app.teardown_appcontext(close_db)

    fresh = not os.path.exists(config.DATABASE_PATH)
    conn = connect()
    try:
        conn.executescript(SCHEMA)
        conn.commit()

        count = conn.execute("SELECT COUNT(*) FROM packages").fetchone()[0]
        if count == 0:
            conn.executemany(
                """
                INSERT INTO packages
                    (name, location, country, duration, price_per_person,
                     emoji, theme, best_time, description)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                SEED_PACKAGES,
            )
            conn.commit()
    finally:
        conn.close()

    if fresh:
        print(f"[init] created database at {config.DATABASE_PATH}")
        print(f"[init] seeded {len(SEED_PACKAGES)} tour packages")
