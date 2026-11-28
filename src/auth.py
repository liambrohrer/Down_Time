
"""
Business authentication interface for FreePeriod.
"""

import streamlit as st

from src.database import (
    register_business,
    authenticate_business
)


def business_login():

    st.title("FreePeriod Business Portal")

    st.write(
        "Log in to manage your business's discounted booking slots."
    )

    login_tab, register_tab = st.tabs([
        "Business Login",
        "Register Business"
    ])

    # --------------------------------
    # LOGIN
    # --------------------------------

    with login_tab:

        with st.form("business_login_form"):

            email = st.text_input("Business email")

            password = st.text_input(
                "Password",
                type="password"
            )

            submitted = st.form_submit_button(
                "Log in",
                type="primary",
                use_container_width=True
            )

            if submitted:

                account = authenticate_business(
                    email,
                    password
                )

                if account:

                    st.session_state["business"] = account

                    st.rerun()

                else:

                    st.error("Incorrect email or password.")

    # --------------------------------
    # REGISTRATION
    # --------------------------------

    with register_tab:

        with st.form("business_register_form"):

            business_name = st.text_input("Business name")

            email = st.text_input(
                "Business email",
                key="register_email"
            )

            password = st.text_input(
                "Create password",
                type="password",
                key="register_password"
            )

            confirm_password = st.text_input(
                "Confirm password",
                type="password"
            )

            submitted = st.form_submit_button(
                "Create business account",
                type="primary",
                use_container_width=True
            )

            if submitted:

                if password != confirm_password:

                    st.error("Passwords do not match.")

                else:

                    success, message = register_business(
                        business_name,
                        email,
                        password
                    )

                    if success:

                        st.success(message)

                        st.info(
                            "You can now log in using your new account."
                        )

                    else:

                        st.error(message)


def require_business_login():
    """
    Display login interface if the business is not authenticated.
    Return the authenticated business account otherwise.
    """

    if "business" not in st.session_state:

        business_login()
        st.stop()

    return st.session_state["business"]


def business_logout():

    if "business" in st.session_state:

        del st.session_state["business"]

    st.rerun()
