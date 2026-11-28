
"""
DownTime home page.
"""

import streamlit as st

from src.database import (
    get_approved_slots,
    get_bookings
)


# ==================================================
# HOME PAGE
# ==================================================

st.title("⏳ DownTime")

st.markdown(
    "### Students are free when businesses are empty. "
    "We match the two."
)

st.write(
    "DownTime analyses each business's booking history "
    "to predict which slots will stay empty, prices them "
    "dynamically and offers them to students whose timetable "
    "has a gap at that time."
)

st.divider()


# ==================================================
# STUDENT AND BUSINESS INTRODUCTION
# ==================================================

student, business = st.columns(2, gap="large")


with student:

    with st.container(border=True):

        st.subheader("🎓 I'm a student")

        st.write(
            "Sign up with your university email, add your "
            "lectures and see discounted padel, beauty and "
            "other experiences that fit the gaps in your week."
        )

        st.page_link(
            "pages/student_timetable.py",
            label="Find deals that fit my timetable",
            icon="➡️"
        )


with business:

    with st.container(border=True):

        st.subheader("🏢 I'm a business")

        st.write(
            "See when you're usually empty, get suggested "
            "discounts for quiet slots and approve the offers "
            "you're happy with. You only pay when we fill a slot."
        )

        st.page_link(
            "pages/business_dashboard.py",
            label="Open the business dashboard",
            icon="➡️"
        )


# ==================================================
# LIVE STATISTICS
# ==================================================

deals = get_approved_slots()
bookings = get_bookings()

saved = sum(
    b["normal_price"] - b["discounted_price"]
    for b in bookings
)

recovered = sum(
    b["discounted_price"]
    for b in bookings
)


st.divider()

st.subheader("DownTime activity")

c1, c2, c3 = st.columns(3)

c1.metric(
    "Live deals",
    len(deals)
)

c2.metric(
    "Saved by students",
    f"£{saved:.2f}"
)

c3.metric(
    "Recovered for businesses",
    f"£{recovered:.2f}"
)
