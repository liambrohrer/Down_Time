
"""
DownTime application entry point.
"""

import streamlit as st

from src.database import init_db


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="DownTime",
    page_icon="⏳",
    layout="wide"
)


# ==================================================
# DATABASE INITIALISATION
# ==================================================

init_db()


# ==================================================
# SIDEBAR NAVIGATION
# ==================================================

st.sidebar.markdown(
    """
    <h2 style="margin-bottom: 0;">⏳ DownTime</h2>
    <p style="color: grey; margin-top: 0;">Find your free time.</p>
    """,
    unsafe_allow_html=True
)

st.sidebar.divider()

home = st.Page(
    "pages/home.py",
    title="Home",
    icon="🏠",
    default=True
)

business = st.Page(
    "pages/business_dashboard.py",
    title="Business Login",
    icon="🏢"
)

student = st.Page(
    "pages/student_timetable.py",
    title="Student Login",
    icon="🎓"
)

pg = st.navigation(
    [home, business, student],
    position="sidebar"
)

pg.run()
