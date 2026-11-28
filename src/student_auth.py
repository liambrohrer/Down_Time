"""
DownTime: student accounts with passwords.

Passwords are never stored. We store a random salt and a PBKDF2 hash,
and compare hashes when someone logs in.
"""

import hashlib
import hmac
import secrets
from datetime import datetime

from src.database import get_connection, is_student_email

ITERATIONS = 200_000
MIN_PASSWORD_LENGTH = 6


def init_students():
    with get_connection() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS students (
                   email      TEXT PRIMARY KEY,
                   salt       TEXT NOT NULL,
                   pw_hash    TEXT NOT NULL,
                   created_at TEXT NOT NULL
               )"""
        )


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS).hex()


def register(email, password, confirm):
    """Create an account. Returns (ok, message)."""
    email = email.strip().lower()
    if not is_student_email(email):
        return False, "DownTime is for students only. Please use your university email (ending in .ac.uk)."
    if len(password) < MIN_PASSWORD_LENGTH:
        return False, f"Your password needs at least {MIN_PASSWORD_LENGTH} characters."
    if password != confirm:
        return False, "The two passwords don't match."
    salt = secrets.token_hex(16)
    try:
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO students (email, salt, pw_hash, created_at) VALUES (?, ?, ?, ?)",
                (email, salt, _hash(password, salt), datetime.now().isoformat(timespec="minutes")),
            )
    except Exception:
        return False, "There's already an account with that email. Try logging in instead."
    return True, "Account created."


def login(email, password):
    """True if the email and password match an account."""
    email = email.strip().lower()
    with get_connection() as conn:
        row = conn.execute("SELECT salt, pw_hash FROM students WHERE email = ?", (email,)).fetchone()
    if row is None:
        return False
    return hmac.compare_digest(_hash(password, row["salt"]), row["pw_hash"])
