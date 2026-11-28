"""
DownTime: student side.

Flow:
1. Sign up with a uni email (.ac.uk only)
2. Tap the hours you're free
3. See discounted slots that fit those hours
4. Book one and see how much you saved
"""

import streamlit as st

from src.database import (
    init_db,
    seed_demo_slots,
    get_approved_slots,
    book_slot,
    is_student_email,
    get_bookings,
)

# Set to False once Liam's business side is putting real slots in the database,
# and before the live demo (otherwise the fake slots come back on every reload).
USE_DEMO_DATA = True

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]
HOURS = list(range(9, 18))  # 9am to 5pm start times
CATEGORY_ICONS = {"padel": "🎾", "beauty": "💅"}

st.set_page_config(page_title="DownTime for students", page_icon="⏳", layout="wide")

init_db()
if USE_DEMO_DATA:
    seed_demo_slots()

# Remember things between clicks
if "email" not in st.session_state:
    st.session_state.email = None
if "free_times" not in st.session_state:
    st.session_state.free_times = set()
if "last_booking" not in st.session_state:
    st.session_state.last_booking = None


def hour_label(h):
    if h == 12:
        return "12pm"
    return f"{h}am" if h < 12 else f"{h - 12}pm"


# ---------------------------------------------------------------- 1. sign up
st.title("⏳ DownTime")
st.caption("Cheap slots at local businesses, matched to when you're free. Students only.")

if st.session_state.email is None:
    st.subheader("Sign up with your uni email")
    email = st.text_input("Uni email", placeholder="you@durham.ac.uk")
    if st.button("Continue", type="primary"):
        if is_student_email(email):
            st.session_state.email = email.strip().lower()
            st.rerun()
        else:
            st.error("DownTime is for students only. Please use your university email (ending in .ac.uk).")
    st.stop()

with st.sidebar:
    st.write(f"Signed in as **{st.session_state.email}**")
    if st.button("Sign out"):
        st.session_state.email = None
        st.session_state.free_times = set()
        st.session_state.last_booking = None
        st.rerun()

# ---------------------------------------------------------- 4. confirmation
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
    if st.button("Back to deals"):
        st.session_state.last_booking = None
        st.rerun()
    st.stop()

# ---------------------------------------------------------- 2. free times
st.subheader("1. When are you free this week?")
st.caption("Tap the hours you don't have lectures.")

cols = st.columns(len(WEEKDAYS) + 1)
cols[0].markdown("&nbsp;")
for h in HOURS:
    cols[0].markdown(f"<div style='height:2.45rem;line-height:2.45rem'>{hour_label(h)}</div>",
                     unsafe_allow_html=True)

new_free = set()
for i, day in enumerate(WEEKDAYS, start=1):
    cols[i].markdown(f"**{day}**")
    for h in HOURS:
        ticked = cols[i].checkbox(
            f"{day} {hour_label(h)}",
            value=(day, h) in st.session_state.free_times,
            key=f"free_{day}_{h}",
            label_visibility="collapsed",
        )
        if ticked:
            new_free.add((day, h))
st.session_state.free_times = new_free

# ---------------------------------------------------------- 3. deals
st.divider()
st.subheader("2. Deals that fit your gaps")

category = st.radio("Show", ["All", "Padel", "Beauty"], horizontal=True)
cat_filter = None if category == "All" else category.lower()

slots = get_approved_slots(cat_filter)
matching = [s for s in slots if (s["day"], s["hour"]) in st.session_state.free_times]

if not st.session_state.free_times:
    st.info("Tick some free hours above and we'll show you deals that fit.")
elif not matching:
    st.warning("No deals in your free hours yet. Try ticking a few more hours.")

show_all = st.toggle("Show all deals, even outside my free hours", value=False)
to_show = slots if show_all else matching

for s in to_show:
    fits = (s["day"], s["hour"]) in st.session_state.free_times
    with st.container(border=True):
        left, mid, right = st.columns([3, 2, 1.2])
        icon = CATEGORY_ICONS.get(s["category"], "📍")
        left.markdown(f"**{icon} {s['business']}**  \n{s['service']}")
        left.caption(f"{s['day']} at {hour_label(s['hour'])}" + ("  ·  ✅ fits your timetable" if fits else ""))
        mid.markdown(
            f"~~£{s['normal_price']:.2f}~~  **£{s['discounted_price']:.2f}**  \n"
            f"<span style='color:#16a34a;font-weight:600'>{s['discount_pct']}% off</span>",
            unsafe_allow_html=True,
        )
        if right.button("Book", key=f"book_{s['id']}", type="primary", use_container_width=True):
            if book_slot(s["id"], st.session_state.email):
                st.session_state.last_booking = s
                st.rerun()
            else:
                st.error("Sorry, someone just booked this one. Try another slot.")

# ---------------------------------------------------------- my bookings
my_bookings = get_bookings(st.session_state.email)
if my_bookings:
    st.divider()
    st.subheader("Your bookings")
    total_saved = sum(b["normal_price"] - b["discounted_price"] for b in my_bookings)
    st.metric("Total saved with DownTime", f"£{total_saved:.2f}")
    for b in my_bookings:
        st.write(f"• **{b['business']}**, {b['service']}, {b['day']} at {hour_label(b['hour'])} "
                 f"for £{b['discounted_price']:.2f}")
