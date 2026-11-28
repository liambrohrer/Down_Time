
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
        padding-top: 100px;
    }

    [data-testid="stSidebarNav"]::before {
        content: "⏳ DownTime";
        display: block;
        font-size: 28px;
        font-weight: 700;
        padding: 0 20px 8px 20px;
        color: var(--text-color);
    }

    [data-testid="stSidebarNav"]::after {
        content: "Find your free time.";
        display: block;
        font-size: 16px;
        padding: 0 20px 20px 20px;
        color: gray;
        border-bottom: 1px solid var(--secondary-background-color);
        margin-bottom: 15px;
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
