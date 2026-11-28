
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

st.markdown(
    """
    <style>
    [data-testid="stSidebarNav"] {
        padding-top: 10px;
    }

    [data-testid="stSidebarNav"]::before {
        content: "⏳ DownTime";
        display: block;
        font-size: 28px;
        font-weight: 700;
        padding: 10px 20px 8px 20px;
        color: var(--text-color);
    }

    </style>
    """,
    unsafe_allow_html=True
)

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
