"""Explore Duniya 2.0 - central configuration."""

import os
import secrets

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
DATABASE_PATH = os.getenv("DATABASE_PATH") or os.path.join(BASE_DIR, "explore_duniya.db")

# ---------------------------------------------------------------------------
# ADMIN ACCESS = EMAIL WHITELIST (there is NO separate admin login page).
# Anyone who logs in with one of these emails automatically gets the admin
# panel. Add / remove addresses as a comma separated list inside your .env
# ---------------------------------------------------------------------------
ADMIN_EMAILS = {
    e.strip().lower()
    for e in os.getenv("ADMIN_EMAILS", "ayushpradhan0208@gmail.com").split(",")
    if e.strip()
}

# ---------------------------------------------------------------------------
# SMTP - the account that SENDS booking receipts.
# Fill these in .env to send real mail. Leave blank and the app still works,
# it simply falls back to a simulated receipt (clearly labelled in the UI).
# ---------------------------------------------------------------------------
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM") or SMTP_USER
SMTP_FROM_NAME = os.getenv("SMTP_FROM_NAME", "Explore Duniya")

SENDER_NAME = "Explore Duniya Team"


def smtp_ready() -> bool:
    """True only when real credentials are present."""
    return bool(SMTP_USER and SMTP_PASSWORD)
