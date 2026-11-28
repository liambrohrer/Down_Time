"""
DownTime: student side, timetable version.

Flow:
1. Sign up with a uni email (.ac.uk only)
2. Add your lectures (or load a sample timetable)
3. DownTime works out your gaps and where you'll be
4. Deals that fit a gap, with walking time from your last lecture
   and a check that you'll make it back for the next one
5. Book and see how much you saved
"""

from datetime import datetime, timedelta
from urllib.parse import quote

import pandas as pd
import streamlit as st

from src.database import (
    init_db,
    seed_demo_slots,
    get_approved_slots,
    book_slot,
    is_student_email,
    get_bookings,
)
from src.locations import BUILDINGS, BUSINESSES, DEFAULT_START, walk_minutes
from src.student_auth import init_students, register, login
from src.price_ramp import DAYS as ALL_DAYS, current_offer, lock_price
from src.sample_data import clear_marketplace, load_sample_marketplace

# Set to False once Liam's business side is putting real slots in the database.
USE_DEMO_DATA = False

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]
LECTURE_START, LECTURE_END = 0, 24   # lectures can be added at any hour
GAP_START, GAP_END = 7, 23           # free gaps are shown from 7am to 11pm
CATEGORY_ICONS = {"padel": "🎾", "beauty": "💅"}
GROUP_CATEGORIES = {"padel"}  # things you can split with friends

SAMPLE_TIMETABLE = [
    {"day": "Mon", "start": 10, "end": 12, "building": "MCS Building"},
    {"day": "Mon", "start": 14, "end": 16, "building": "Science Site (Chemistry/Physics)"},
    {"day": "Tue", "start": 9,  "end": 10, "building": "Elvet Riverside"},
    {"day": "Tue", "start": 13, "end": 15, "building": "MCS Building"},
    {"day": "Wed", "start": 10, "end": 11, "building": "Calman Learning Centre"},
    {"day": "Wed", "start": 15, "end": 17, "building": "Teaching and Learning Centre"},
    {"day": "Thu", "start": 9,  "end": 10, "building": "Law School (Palatine Centre)"},
    {"day": "Thu", "start": 11, "end": 13, "building": "MCS Building"},
    {"day": "Fri", "start": 10, "end": 12, "building": "Calman Learning Centre"},
]

st.set_page_config(page_title="DownTime for students", page_icon="⏳", layout="wide")

init_db()
init_students()
if USE_DEMO_DATA:
    seed_demo_slots()

for key, default in [("email", None), ("lectures", []), ("last_booking", None)]:
    if key not in st.session_state:
        st.session_state[key] = default


def hour_label(h):
    h = h % 24
    if h == 0:
        return "12am"
    if h == 12:
        return "12pm"
    return f"{h}am" if h < 12 else f"{h - 12}pm"


# ---------------------------------------------------------------- timetable logic

def lectures_on(day):
    return sorted([l for l in st.session_state.lectures if l["day"] == day], key=lambda l: l["start"])


def is_busy(day, hour):
    return any(l["start"] < hour + 1 and l["end"] > hour for l in lectures_on(day))


def free_gaps(day):
    """Free blocks of time on a day, as (start, end) hours."""
    gaps, start = [], None
    for h in range(GAP_START, GAP_END):
        if not is_busy(day, h):
            start = h if start is None else start
        elif start is not None:
            gaps.append((start, h))
            start = None
    if start is not None:
        gaps.append((start, GAP_END))
    return gaps


def check_slot(slot):
    """
    Does this 1-hour slot fit the student's timetable, including walking?
    Returns None if they're in a lecture, otherwise a dict with the details.
    """
    day, hour = slot["day"], slot["hour"]
    if day not in WEEKDAYS or is_busy(day, hour):
        return None

    todays = lectures_on(day)
    before = [l for l in todays if l["end"] <= hour]
    after = [l for l in todays if l["start"] >= hour + 1]
    prev_lec = before[-1] if before else None
    next_lec = after[0] if after else None

    from_building = prev_lec["building"] if prev_lec else DEFAULT_START
    walk_there = walk_minutes(from_building, slot["business"])
    walk_back = walk_minutes(next_lec["building"], slot["business"]) if next_lec else None

    spare_before = (hour - prev_lec["end"]) * 60 if prev_lec else 999
    spare_after = (next_lec["start"] - (hour + 1)) * 60 if next_lec else 999

    late_start = max(0, (walk_there or 0) - spare_before)
    late_back = max(0, (walk_back or 0) - spare_after)

    return {
        "from_building": from_building,
        "walk_there": walk_there,
        "next_lec": next_lec,
        "walk_back": walk_back,
        "late_start": late_start,
        "late_back": late_back,
        "fits": late_start == 0 and late_back == 0,
    }


# ---------------------------------------------------------------- 1. sign up
st.title("⏳ DownTime")
st.caption("Cheap slots at local businesses, matched to the gaps in your timetable. Students only.")

if st.session_state.email is None:
    log_in_tab, sign_up_tab = st.tabs(["Log in", "Create an account"])

    with log_in_tab:
        with st.form("log_in"):
            email = st.text_input("Uni email", placeholder="you@durham.ac.uk")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Log in", type="primary"):
                if login(email, password):
                    st.session_state.email = email.strip().lower()
                    st.rerun()
                else:
                    st.error("Wrong email or password. New here? Create an account in the other tab.")

    with sign_up_tab:
        with st.form("sign_up"):
            new_email = st.text_input("Uni email", placeholder="you@durham.ac.uk", key="new_email")
            new_password = st.text_input("Password (at least 6 characters)", type="password", key="new_password")
            confirm = st.text_input("Confirm password", type="password", key="confirm_password")
            if st.form_submit_button("Create account", type="primary"):
                ok, message = register(new_email, new_password, confirm)
                if ok:
                    st.session_state.email = new_email.strip().lower()
                    st.rerun()
                else:
                    st.error(message)
    st.stop()

with st.sidebar:
    st.write(f"Signed in as **{st.session_state.email}**")
    if st.button("Sign out"):
        for key in ("email", "last_booking"):
            st.session_state[key] = None
        st.session_state.lectures = []
        st.rerun()

    # Demo clock: prices drop as a slot gets closer, so let us show that live
    with st.expander("🕒 Demo clock"):
        pretend = st.toggle("Pretend it's another time", key="demo_clock_on")
        if pretend:
            demo_day = st.selectbox("Day", ALL_DAYS, index=1, key="demo_day")
            demo_hour = st.selectbox("Time", range(24), index=7, format_func=lambda h: f"{h:02d}:00", key="demo_hour")

    # Presenter tools: empty start for the live demo, then fill it with sample deals
    with st.expander("🎬 Presenter tools"):
        if st.button("Load sample marketplace", use_container_width=True):
            added = load_sample_marketplace()
            st.toast(f"Added {added} sample deals")
            st.rerun()
        if st.button("Clear all deals and bookings", use_container_width=True):
            clear_marketplace()
            st.toast("Cleared. Accounts are kept.")
            st.rerun()

if st.session_state.get("demo_clock_on"):
    _today = datetime.now()
    _monday = (_today - timedelta(days=_today.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    NOW = _monday + timedelta(days=ALL_DAYS.index(st.session_state.demo_day), hours=st.session_state.demo_hour)
else:
    NOW = datetime.now()


def when_label(hours_before):
    return f"{int(hours_before // 24)} days before" if hours_before >= 48 else f"{int(hours_before)} hours before"

# ---------------------------------------------------------------- 5. confirmation
if st.session_state.last_booking:
    b = st.session_state.last_booking
    saved = b["normal_price"] - b["discounted_price"]
    st.success("Booking confirmed! 🎉")
    st.markdown(
        f"### {b['business']}\n"
        f"**{b['service']}**, {b['day']} at {hour_label(b['hour'])}\n\n"
        f"You paid **£{b['discounted_price']:.2f}** instead of £{b['normal_price']:.2f}, "
        f"so you saved **£{saved:.2f}**."
    )
    players = b.get("players", 1)
    if players > 1:
        each = b["discounted_price"] / players
        st.markdown(f"#### 👥 Split {players} ways: **£{each:.2f} each**")
        invite = (f"{b['service']} at {b['business']}, {b['day']} {hour_label(b['hour'])}. "
                  f"Booked on DownTime for £{b['discounted_price']:.2f}, so it's £{each:.2f} each. You in?")
        st.link_button("📲 Send the invite on WhatsApp", f"https://wa.me/?text={quote(invite)}")
    if b.get("walk_note"):
        st.info(b["walk_note"])
    if st.button("Back to deals"):
        st.session_state.last_booking = None
        st.rerun()
    st.stop()

# ---------------------------------------------------------------- 2. timetable
st.subheader("1. Your timetable")

top_left, top_right = st.columns([3, 1])
top_left.caption("Add your lectures, or load a sample week. (The full version syncs with your uni timetable.)")
if top_right.button("Load sample timetable", use_container_width=True):
    st.session_state.lectures = [dict(l) for l in SAMPLE_TIMETABLE]
    st.rerun()

with st.form("add_lecture", clear_on_submit=False):
    c1, c2, c3, c4, c5 = st.columns([1, 1, 1, 3, 1.2])
    day = c1.selectbox("Day", WEEKDAYS)
    start = c2.selectbox("Start", range(LECTURE_START, LECTURE_END), index=9, format_func=hour_label)
    end = c3.selectbox("End", range(LECTURE_START + 1, LECTURE_END + 1), index=10, format_func=hour_label)
    building = c4.selectbox("Building", sorted(BUILDINGS))
    c5.markdown("<div style='height:1.8rem'></div>", unsafe_allow_html=True)
    if c5.form_submit_button("Add lecture", use_container_width=True):
        if end <= start:
            st.error("The lecture needs to end after it starts.")
        else:
            st.session_state.lectures.append({"day": day, "start": start, "end": end, "building": building})
            st.rerun()

if st.session_state.lectures:
    day_cols = st.columns(len(WEEKDAYS))
    for col, d in zip(day_cols, WEEKDAYS):
        col.markdown(f"**{d}**")
        for l in lectures_on(d):
            col.markdown(
                f"<div style='background:#eef2ff;border-radius:6px;padding:4px 8px;margin-bottom:4px;font-size:0.85rem'>"
                f"📚 {hour_label(l['start'])} to {hour_label(l['end'])}<br>{l['building']}</div>",
                unsafe_allow_html=True,
            )
        for g_start, g_end in free_gaps(d):
            col.markdown(
                f"<div style='background:#ecfdf5;border-radius:6px;padding:4px 8px;margin-bottom:4px;font-size:0.85rem'>"
                f"🟢 Free {hour_label(g_start)} to {hour_label(g_end)}</div>",
                unsafe_allow_html=True,
            )
    if st.button("Clear timetable"):
        st.session_state.lectures = []
        st.rerun()
else:
    st.info("Add a few lectures (or load the sample timetable) and we'll find deals that fit your gaps.")
    st.stop()

# ---------------------------------------------------------------- 3 + 4. deals
st.divider()
st.subheader("2. Deals that fit your gaps")

f1, f2 = st.columns([2, 2])
category = f1.radio("Show", ["All", "Padel", "Beauty"], horizontal=True)
include_tight = f2.toggle("Include tight ones (you might be a few minutes late)", value=True)

cat_filter = None if category == "All" else category.lower()
results = []
for s in get_approved_slots(cat_filter):
    check = check_slot(s)
    if check is None:
        continue
    if not check["fits"] and not include_tight:
        continue
    results.append((s, check))

# Best first: fits before tight, then shortest walk, then biggest discount
results.sort(key=lambda r: (not r[1]["fits"], r[1]["walk_there"] or 99, -r[0]["discount_pct"]))

if not results:
    st.warning("No deals fit your gaps right now. Check back later, businesses add new slots all the time.")

map_points = []
for s, c in results:
    with st.container(border=True):
        left, mid, right = st.columns([3.2, 1.8, 1.1])
        icon = CATEGORY_ICONS.get(s["category"], "📍")
        left.markdown(f"**{icon} {s['business']}**  \n{s['service']}, {s['day']} at {hour_label(s['hour'])}")

        if c["walk_there"] is not None:
            walk_line = f"🚶 {c['walk_there']} min walk from {c['from_building']}"
        else:
            walk_line = "📍 Location coming soon"
        if c["next_lec"]:
            walk_line += (f"  ·  back at {c['next_lec']['building']} for "
                          f"{hour_label(c['next_lec']['start'])}")
        left.caption(walk_line)

        if c["fits"]:
            left.markdown("✅ **Fits your gap**")
        else:
            reasons = []
            if c["late_start"]:
                reasons.append(f"you'd arrive about {c['late_start']} min late")
            if c["late_back"]:
                reasons.append(f"about {c['late_back']} min late for your next lecture")
            left.markdown(f"⚠️ **Tight**: {' and '.join(reasons)}")

        offer = current_offer(s, NOW)
        mid.markdown(
            f"~~£{s['normal_price']:.2f}~~  **£{offer['price']:.2f}**  \n"
            f"<span style='color:#16a34a;font-weight:600'>{offer['pct']}% off now</span>",
            unsafe_allow_html=True,
        )
        if offer["next"]:
            mid.caption(f"⏬ {offer['next']['pct']}% off (£{offer['next']['price']:.2f}) "
                        f"from {when_label(offer['next']['hours_before'])}, if it's still free")
        else:
            mid.caption("🔥 Best price, it won't drop further")
        players = 1
        if s["category"] in GROUP_CATEGORIES:
            players = mid.selectbox("Players", [1, 2, 3, 4], index=3, key=f"players_{s['id']}",
                                    format_func=lambda n: "Just me" if n == 1 else f"{n} players")
            if players > 1:
                mid.markdown(f"👥 **£{offer['price'] / players:.2f} each**")

        if right.button("Book", key=f"book_{s['id']}", type="primary", use_container_width=True):
            lock_price(s["id"], offer["pct"], offer["price"])
            if book_slot(s["id"], st.session_state.email):
                booked = dict(s)
                booked["discount_pct"], booked["discounted_price"] = offer["pct"], offer["price"]
                booked["players"] = players
                if c["walk_there"] is not None:
                    booked["walk_note"] = (f"🚶 {c['walk_there']} min walk from {c['from_building']}. "
                                           + (f"Leave by {hour_label(s['hour'] + 1)} to make your "
                                              f"{hour_label(c['next_lec']['start'])} lecture."
                                              if c["next_lec"] else "No lectures after, enjoy it!"))
                st.session_state.last_booking = booked
                st.rerun()
            else:
                st.error("Sorry, someone just booked this one. Try another slot.")

    if s["business"] in BUSINESSES:
        lat, lon = BUSINESSES[s["business"]]
        map_points.append({"lat": lat, "lon": lon})

if map_points:
    with st.expander("🗺️ See these deals on a map"):
        lecture_points = [{"lat": BUILDINGS[l["building"]][0], "lon": BUILDINGS[l["building"]][1]}
                          for l in st.session_state.lectures]
        st.map(pd.DataFrame(map_points + lecture_points), zoom=14)
        st.caption("Deals and your lecture buildings.")

# ---------------------------------------------------------------- my bookings
my_bookings = get_bookings(st.session_state.email)
if my_bookings:
    st.divider()
    st.subheader("Your bookings")
    total_saved = sum(b["normal_price"] - b["discounted_price"] for b in my_bookings)
    st.metric("Total saved with DownTime", f"£{total_saved:.2f}")
    for b in my_bookings:
        st.write(f"• **{b['business']}**, {b['service']}, {b['day']} at {hour_label(b['hour'])} "
                 f"for £{b['discounted_price']:.2f}")