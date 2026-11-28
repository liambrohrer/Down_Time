"""
DownTime shared database.

Both the business dashboard and the student app read and write through
these functions, so a slot approved on one page shows up on the other.

Slot status goes: suggested -> approved -> booked
"""

import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "downtime.db"

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create the tables if they don't exist yet. Safe to call every time the app starts."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS slots (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                business         TEXT    NOT NULL,
                category         TEXT    NOT NULL,   -- 'padel' or 'beauty'
                service          TEXT    NOT NULL,   -- e.g. 'Court hire (1 hr)'
                day              TEXT    NOT NULL,   -- 'Mon' ... 'Sun'
                hour             INTEGER NOT NULL,   -- start hour, 24h (14 = 2pm)
                normal_price     REAL    NOT NULL,
                min_price        REAL    NOT NULL,   -- business never goes below this
                pct_empty        REAL    NOT NULL,   -- 0 to 1, from booking history
                discount_pct     INTEGER NOT NULL,   -- e.g. 25 means 25% off
                discounted_price REAL    NOT NULL,
                status           TEXT    NOT NULL DEFAULT 'suggested'
            );

            CREATE TABLE IF NOT EXISTS bookings (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                slot_id       INTEGER NOT NULL REFERENCES slots(id),
                student_email TEXT    NOT NULL,
                booked_at     TEXT    NOT NULL
            );

            CREATE TABLE IF NOT EXISTS business_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                business_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL
            );
            """
        )


# ---------- writing (mostly the business side) ----------

def add_slot(business, category, service, day, hour,
             normal_price, min_price, pct_empty, discount_pct, discounted_price,
             status="suggested"):
    with get_connection() as conn:
        cur = conn.execute(
            """INSERT INTO slots (business, category, service, day, hour, normal_price,
                                  min_price, pct_empty, discount_pct, discounted_price, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (business, category, service, day, hour, normal_price,
             min_price, pct_empty, discount_pct, discounted_price, status),
        )
        return cur.lastrowid


def approve_slot(slot_id):
    with get_connection() as conn:
        conn.execute("UPDATE slots SET status = 'approved' WHERE id = ? AND status = 'suggested'", (slot_id,))


def clear_slots():
    """Wipe everything. Handy for resetting before the demo."""
    with get_connection() as conn:
        conn.execute("DELETE FROM bookings")
        conn.execute("DELETE FROM slots")


# ---------- reading ----------

def _rows(query, params=()):
    with get_connection() as conn:
        return [dict(r) for r in conn.execute(query, params).fetchall()]


def get_all_slots():
    return _rows("SELECT * FROM slots ORDER BY business, day, hour")


def get_slots_by_status(status):
    return _rows("SELECT * FROM slots WHERE status = ? ORDER BY day, hour", (status,))


def get_approved_slots(category=None):
    """What students can see and book."""
    if category:
        return _rows(
            "SELECT * FROM slots WHERE status = 'approved' AND category = ? ORDER BY day, hour",
            (category,),
        )
    return get_slots_by_status("approved")


# ---------- student side ----------

def is_student_email(email):
    return email.strip().lower().endswith(".ac.uk")


def book_slot(slot_id, student_email):
    """Book an approved slot. Returns True if it worked, False if someone got there first."""
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE slots SET status = 'booked' WHERE id = ? AND status = 'approved'", (slot_id,)
        )
        if cur.rowcount == 0:
            return False
        conn.execute(
            "INSERT INTO bookings (slot_id, student_email, booked_at) VALUES (?, ?, ?)",
            (slot_id, student_email, datetime.now().isoformat(timespec="minutes")),
        )
        return True


def get_bookings(student_email=None):
    query = """SELECT b.id AS booking_id, b.student_email, b.booked_at, s.*
               FROM bookings b JOIN slots s ON s.id = b.slot_id"""
    if student_email:
        return _rows(query + " WHERE b.student_email = ? ORDER BY b.booked_at DESC", (student_email,))
    return _rows(query + " ORDER BY b.booked_at DESC")


# ---------- placeholder data so both of you can build right now ----------

def seed_demo_slots():
    """
    A few made-up slots so the student side has something to show before
    the real pricing is ready. Only runs if the table is empty.
    Delete or replace once pricing.py is filling the table.
    """
    if get_all_slots():
        return
    demo = [
        # business,               category, service,                 day,   hour, normal, min, empty, disc
        ("Durham Padel Club",     "padel",  "Court hire (1 hr)",     "Tue", 11, 40.0, 20.0, 0.85, 40),
        ("Durham Padel Club",     "padel",  "Court hire (1 hr)",     "Wed", 14, 40.0, 20.0, 0.70, 25),
        ("Riverside Padel",       "padel",  "Court hire (1 hr)",     "Thu", 10, 36.0, 18.0, 0.90, 40),
        ("Riverside Padel",       "padel",  "Court hire (1 hr)",     "Mon", 15, 36.0, 18.0, 0.55, 15),
        ("Claypath Hair Studio",  "beauty", "Cut and blow dry",      "Tue", 14, 45.0, 30.0, 0.75, 25),
        ("Claypath Hair Studio",  "beauty", "Cut and blow dry",      "Fri", 11, 45.0, 30.0, 0.50, 15),
        ("Viaduct Nails",         "beauty", "Gel manicure",          "Wed", 13, 30.0, 18.0, 0.82, 40),
        ("Viaduct Nails",         "beauty", "Gel manicure",          "Thu", 15, 30.0, 18.0, 0.65, 25),
    ]
    for b, cat, svc, day, hour, normal, min_p, empty, disc in demo:
        price = max(round(normal * (1 - disc / 100), 2), min_p)
        add_slot(b, cat, svc, day, hour, normal, min_p, empty, disc, price, status="approved")


import hashlib
import secrets
import hmac


def hash_password(password, salt=None):
    """Hash a password using PBKDF2 with a random salt."""

    if salt is None:
        salt = secrets.token_hex(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        310_000
    ).hex()

    return password_hash, salt


def register_business(business_name, email, password):
    """Register a new business account."""

    email = email.strip().lower()
    business_name = business_name.strip()

    if not business_name or not email or not password:
        return False, "Please complete all fields."

    if len(password) < 8:
        return False, "Password must be at least 8 characters."

    password_hash, salt = hash_password(password)

    try:
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO business_accounts
                (business_name, email, password_hash, salt)
                VALUES (?, ?, ?, ?)
                """,
                (business_name, email, password_hash, salt)
            )

        return True, "Account created successfully."

    except sqlite3.IntegrityError:
        return False, "An account with this email already exists."


def authenticate_business(email, password):
    """Check business login credentials."""

    email = email.strip().lower()

    with get_connection() as conn:
        account = conn.execute(
            """
            SELECT * FROM business_accounts
            WHERE email = ?
            """,
            (email,)
        ).fetchone()

    if account is None:
        return None

    password_hash, _ = hash_password(
        password,
        account["salt"]
    )

    if hmac.compare_digest(
        password_hash,
        account["password_hash"]
    ):
        return {
            "id": account["id"],
            "business_name": account["business_name"],
            "email": account["email"]
        }

    return None

def get_business_slots(business_name):
    """Retrieve all slots belonging to a particular business."""

    return _rows(
        """
        SELECT *
        FROM slots
        WHERE business = ?
        ORDER BY
            CASE day
                WHEN 'Mon' THEN 1
                WHEN 'Tue' THEN 2
                WHEN 'Wed' THEN 3
                WHEN 'Thu' THEN 4
                WHEN 'Fri' THEN 5
                WHEN 'Sat' THEN 6
                WHEN 'Sun' THEN 7
            END,
            hour
        """,
        (business_name,)
    )

if __name__ == "__main__":
    # Quick self-test: python src/database.py
    init_db()
    clear_slots()
    seed_demo_slots()
    print(len(get_approved_slots()), "approved slots")
    first = get_approved_slots("padel")[0]
    print("Booking:", first["business"], first["day"], first["hour"], "->", book_slot(first["id"], "luca@durham.ac.uk"))
    print("Double booking blocked:", not book_slot(first["id"], "someone@durham.ac.uk"))
    print("Bookings:", len(get_bookings()))
    print("Gmail rejected:", not is_student_email("luca@gmail.com"))
    clear_slots()
