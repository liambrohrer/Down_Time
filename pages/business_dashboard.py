"""
DownTime - Business Dashboard

Allows authenticated businesses to:
1. Upload historical booking data.
2. Analyse historical occupancy.
3. Generate discount recommendations.
4. Approve and publish offers.
5. Manage existing offers and bookings.
"""

import streamlit as st
import pandas as pd
import plotly.express as px

from src.database import (
    init_db,
    add_slot,
    get_business_slots,
    get_slots_by_status,
    approve_slot
)

from src.auth import (
    require_business_login,
    business_logout
)

from src.data_processing import (
    process_booking_history,
    create_occupancy_summary
)

from src.pricing import generate_price_recommendations
from src.price_ramp import schedule, current_offer


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="DownTime | Business Dashboard",
    page_icon="🏢",
    layout="wide"
)

init_db()


# ==================================================
# AUTHENTICATION
# ==================================================

business = require_business_login()

business_name = business["business_name"]

# Header
col1, col2 = st.columns([4, 1])

with col1:
    st.title(f"🏢 {business_name}")
    st.caption("Business management dashboard")

with col2:
    st.write("")
    st.write("")
    if st.button("Log out", use_container_width=True):
        business_logout()

st.divider()


# ==================================================
# HISTORICAL BOOKING DATA
# ==================================================

st.header("Upload booking history")

st.write(
    "Upload your historical booking records to identify "
    "periods of low demand and generate student discounts."
)

st.caption(
    "Your CSV should contain: business, category, service, "
    "day, hour, booked, normal_price and min_price."
)

uploaded_file = st.file_uploader(
    "Upload historical bookings",
    type=["csv"],
    key=f"upload_{business['id']}"
)


# Process uploaded data
if uploaded_file is not None:

    try:

        history = process_booking_history(uploaded_file)

        # Only retain records belonging to the logged-in business
        business_history = history[
            history["business"] == business_name
        ].copy()

        if business_history.empty:

            st.error(
                "No records were found for your business. "
                "Please check the business name in your CSV."
            )

            st.session_state.pop("business_history", None)

        else:

            st.session_state["business_history"] = business_history

            st.success(
                f"Successfully processed booking history "
                f"for {business_name}."
            )

    except Exception as e:

        st.error(f"Could not process booking history: {e}")


# Retrieve previously uploaded data during the session
business_history = st.session_state.get(
    "business_history"
)


# ==================================================
# HISTORICAL OCCUPANCY
# ==================================================

if business_history is not None:

    st.divider()

    st.header("Historical occupancy")

    # Overall statistics
    total_observations = business_history[
        "booking_count"
    ].sum()

    total_booked = (
        business_history["occupancy"]
        * business_history["booking_count"]
    ).sum()

    overall_occupancy = (
        total_booked / total_observations * 100
        if total_observations > 0 else 0
    )

    empty_percentage = 100 - overall_occupancy

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Average occupancy",
        f"{overall_occupancy:.1f}%"
    )

    col2.metric(
        "Historically empty",
        f"{empty_percentage:.1f}%"
    )

    col3.metric(
        "Booking observations",
        int(total_observations)
    )

    # Occupancy heatmap
    st.subheader("Occupancy by day and time")

    occupancy_matrix = create_occupancy_summary(
        business_history
    )

    fig = px.imshow(
        occupancy_matrix,
        labels={
            "x": "Hour",
            "y": "Day",
            "color": "Occupancy (%)"
        },
        x=occupancy_matrix.columns,
        y=occupancy_matrix.index,
        color_continuous_scale="RdYlGn",
        range_color=[0, 100],
        text_auto=".0f",
        aspect="auto"
    )

    fig.update_layout(
        height=400,
        coloraxis_colorbar_title="Occupancy (%)"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )


    # ==================================================
    # DISCOUNT RECOMMENDATIONS
    # ==================================================

    st.divider()

    st.header("Suggested student discounts")

    max_discount = st.slider(
        "Maximum discount you are willing to offer",
        min_value=30,
        max_value=80,
        value=40,
        step=5
    )

    st.caption(
        f"Maximum permitted discount: {max_discount}%"
    )

    st.write(
        "The pricing engine uses historical occupancy "
        "to recommend discounts for quieter periods."
    )

    recommendations = generate_price_recommendations(
        business_history,
        max_discount=max_discount
    )

    recommendations_df = pd.DataFrame(
        recommendations
    )

    # Format table for display
    display_df = recommendations_df.copy()

    display_df["pct_empty"] = (
        display_df["pct_empty"] * 100
    ).round(1)

    display_df["normal_price"] = display_df[
        "normal_price"
    ].map(lambda x: f"£{x:.2f}")

    display_df["discounted_price"] = display_df[
        "discounted_price"
    ].map(lambda x: f"£{x:.2f}")

    display_df = display_df.rename(columns={
        "day": "Day",
        "hour": "Hour",
        "service": "Service",
        "pct_empty": "Historically empty (%)",
        "normal_price": "Normal price",
        "discount_pct": "Discount (%)",
        "discounted_price": "Student price"
    })

    # Format table with occupancy-based colours
    styled_df = display_df[[
        "Day",
        "Hour",
        "Service",
        "Historically empty (%)",
        "Normal price",
        "Discount (%)",
        "Student price"
    ]].style.background_gradient(
        cmap="RdYlGn_r",
        subset=["Historically empty (%)"],
        vmin=0,
        vmax=100
    )
    
    st.dataframe(
        styled_df,
        use_container_width=True,
        hide_index=True
    )

    # How the price drops in the days leading up to each slot
    st.subheader("Price drops leading up to the slot")
    st.write(
        "The discount above is the most a student can get. Each slot starts with a smaller "
        "discount and drops further the closer it gets without being booked, reaching the "
        "full discount only in the last 4 hours. You never go below your minimum price."
    )
    if recommendations:
        example_labels = [
            f"{r['day']} {int(r['hour']):02d}:00, {r['service']} (up to {r['discount_pct']}% off)"
            for r in recommendations
        ]
        picked = st.selectbox("See the schedule for", example_labels)
        r = recommendations[example_labels.index(picked)]
        st.dataframe(
            pd.DataFrame(schedule(r["normal_price"], r["min_price"], r["discount_pct"])),
            use_container_width=True,
            hide_index=True,
        )


    # ==================================================
    # APPROVE MULTIPLE RECOMMENDATIONS
    # ==================================================

    st.divider()

    st.subheader("Publish discounted slots")

    st.write(
        "Select one or more recommended time slots "
        "to publish as student offers."
    )

    recommendation_options = {}

    for i, row in enumerate(recommendations):

        label = (
            f"{row['day']} at {row['hour']:02d}:00 | "
            f"{row['service']} | "
            f"£{row['discounted_price']:.2f} "
            f"({row['discount_pct']}% off)"
        )

        recommendation_options[label] = i

    if recommendation_options:

        selected_labels = st.multiselect(
            "Select time slots to publish",
            options=list(recommendation_options.keys())
        )

        selected_recommendations = [
            recommendations[recommendation_options[label]]
            for label in selected_labels
        ]

        if selected_recommendations:

            st.write(
                f"**{len(selected_recommendations)} "
                "time slots selected**"
            )

            preview_df = pd.DataFrame(selected_recommendations)

            st.dataframe(
                preview_df[[
                    "day",
                    "hour",
                    "service",
                    "normal_price",
                    "discount_pct",
                    "discounted_price"
                ]],
                use_container_width=True,
                hide_index=True
            )

            if st.button(
                "Approve and publish selected offers",
                type="primary",
                use_container_width=True
            ):

                existing_slots = get_business_slots(business_name)

                existing_keys = {
                    (slot["day"], slot["hour"], slot["service"])
                    for slot in existing_slots
                }

                published = 0
                skipped = 0

                for selected in selected_recommendations:

                    slot_key = (
                        selected["day"],
                        selected["hour"],
                        selected["service"]
                    )

                    if slot_key in existing_keys:
                        skipped += 1
                        continue

                    add_slot(
                        business=business_name,
                        category=selected["category"],
                        service=selected["service"],
                        day=selected["day"],
                        hour=selected["hour"],
                        normal_price=selected["normal_price"],
                        min_price=selected["min_price"],
                        pct_empty=selected["pct_empty"],
                        discount_pct=selected["discount_pct"],
                        discounted_price=selected["discounted_price"],
                        status="approved"
                    )

                    existing_keys.add(slot_key)
                    published += 1

                if published:
                    st.success(
                        f"Successfully published {published} offers!"
                    )

                if skipped:
                    st.warning(
                        f"{skipped} offers were skipped because "
                        "matching time slots already exist."
                    )

                st.rerun()

    else:
        st.info("No recommendations available.")

# ==================================================
# MANAGE OFFERS AND BOOKINGS
# ==================================================

st.divider()

st.header("Manage your offers")


# Retrieve only this business's slots
all_slots = get_business_slots(business_name)

# Separate by status
pending_slots = [
    slot for slot in all_slots
    if slot["status"] == "suggested"
]

active_slots = [
    slot for slot in all_slots
    if slot["status"] == "approved"
]

booked_slots = [
    slot for slot in all_slots
    if slot["status"] == "booked"
]


# Display counts
col1, col2, col3 = st.columns(3)

col1.metric("Pending approval", len(pending_slots))
col2.metric("Active offers", len(active_slots))
col3.metric("Booked slots", len(booked_slots))


# --------------------------------------------------
# PENDING OFFERS
# --------------------------------------------------

st.subheader("Pending approval")

if pending_slots:

    for slot in pending_slots:

        with st.container(border=True):

            col1, col2, col3 = st.columns([3, 2, 1])

            with col1:

                st.write(f"**{slot['service']}**")

                st.caption(
                    f"{slot['day']} at {slot['hour']:02d}:00"
                )

            with col2:

                st.write(
                    f"£{slot['discounted_price']:.2f} "
                    f"({slot['discount_pct']}% off)"
                )

            with col3:

                if st.button(
                    "Approve",
                    key=f"approve_{slot['id']}"
                ):

                    approve_slot(slot["id"])

                    st.success("Offer approved!")

                    st.rerun()

else:

    st.info("You have no pending offers.")


# --------------------------------------------------
# ACTIVE OFFERS
# --------------------------------------------------

st.subheader("Active offers")

if active_slots:

    active_rows = []
    for slot in active_slots:
        offer = current_offer(slot)
        active_rows.append({
            "Service": slot["service"],
            "Day": slot["day"],
            "Time": f"{int(slot['hour']):02d}:00",
            "Normal price": f"£{slot['normal_price']:.2f}",
            "Discount now": f"{offer['pct']}%",
            "Price now": f"£{offer['price']:.2f}",
            "Max discount": f"{slot['discount_pct']}%",
            "Starts in": f"{offer['hours_left']:.0f} hours",
        })

    st.dataframe(
        pd.DataFrame(active_rows),
        use_container_width=True,
        hide_index=True
    )

else:

    st.info("You have no active offers.")


# --------------------------------------------------
# BOOKED SLOTS
# --------------------------------------------------

st.subheader("Booked slots")

if booked_slots:

    booked_df = pd.DataFrame(booked_slots)

    st.dataframe(
        booked_df[[
            "service",
            "day",
            "hour",
            "normal_price",
            "discounted_price"
        ]],
        use_container_width=True,
        hide_index=True
    )

else:

    st.info("No students have booked your offers yet.")