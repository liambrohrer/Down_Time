
"""
FreePeriod - Business Dashboard

Businesses can analyse historical booking data,
review suggested discounts and approve offers.
"""

import streamlit as st
import pandas as pd
import plotly.express as px

from src.database import (
    init_db,
    add_slot,
    get_all_slots,
    get_slots_by_status,
    approve_slot
)

from src.data_processing import (
    process_booking_history,
    create_occupancy_summary
)

from src.pricing import generate_price_recommendations


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="FreePeriod | Business Dashboard",
    page_icon="🏢",
    layout="wide"
)

init_db()


# --------------------------------------------------
# HEADER
# --------------------------------------------------

st.title("🏢 Business Dashboard")

st.write(
    "Analyse your booking history, identify empty slots "
    "and offer exclusive student discounts."
)

st.divider()


# --------------------------------------------------
# UPLOAD HISTORICAL DATA
# --------------------------------------------------

st.header("1. Upload booking history")

st.write(
    "Upload a CSV containing your historical booking records. "
    "Each row should represent one booking opportunity."
)

uploaded_file = st.file_uploader(
    "Upload historical bookings",
    type=["csv"]
)


if uploaded_file is not None:

    try:

        history = process_booking_history(uploaded_file)

        st.session_state["history"] = history

        st.success("Booking history successfully processed.")

    except Exception as e:

        st.error(f"Error processing CSV: {e}")


# --------------------------------------------------
# DISPLAY HISTORICAL OCCUPANCY
# --------------------------------------------------

if "history" in st.session_state:

    history = st.session_state["history"]

    st.header("2. Historical occupancy")

    businesses = sorted(history["business"].unique())

    selected_business = st.selectbox(
        "Select business",
        businesses
    )

    business_history = history[
        history["business"] == selected_business
    ].copy()

    # Calculate overall occupancy
    overall_occupancy = (
        business_history["occupancy"].mean() * 100
    )

    total_observations = business_history["booking_count"].sum()

    empty_percentage = (
        business_history["pct_empty"]
        * business_history["booking_count"]
    ).sum() / total_observations * 100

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
        total_observations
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
        coloraxis_colorbar_title="Occupancy (%)",
        height=400
    )

    st.plotly_chart(fig, use_container_width=True)


    # --------------------------------------------------
    # GENERATE DISCOUNT RECOMMENDATIONS
    # --------------------------------------------------

    st.divider()

    st.header("3. Suggested student discounts")

    st.write(
        "The pricing engine identifies historically quiet "
        "periods and recommends discounts."
    )

    recommendations = generate_price_recommendations(
        business_history
    )

    recommendations_df = pd.DataFrame(recommendations)

    # Display recommendations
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
        "discounted_price": "Suggested price"
    })

    st.dataframe(
        display_df[[
            "Day",
            "Hour",
            "Service",
            "Historically empty (%)",
            "Normal price",
            "Discount (%)",
            "Suggested price"
        ]],
        use_container_width=True,
        hide_index=True
    )


    # --------------------------------------------------
    # APPROVE RECOMMENDED SLOTS
    # --------------------------------------------------

    st.subheader("Approve discounted slots")

    st.write(
        "Select a recommendation to publish it to the student app."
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

        selected_label = st.selectbox(
            "Choose a slot",
            list(recommendation_options.keys())
        )

        selected_index = recommendation_options[selected_label]

        selected = recommendations[selected_index]

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Original price",
            f"£{selected['normal_price']:.2f}"
        )

        col2.metric(
            "Discount",
            f"{selected['discount_pct']}%"
        )

        col3.metric(
            "Student price",
            f"£{selected['discounted_price']:.2f}"
        )

        if st.button(
            "Approve and publish offer",
            type="primary"
        ):

            try:

                add_slot(
                    business=selected["business"],
                    category=selected["category"],
                    service=selected["service"],
                    day=selected["day"],
                    hour=selected["hour"],
                    normal_price=selected["normal_price"],
                    min_price=selected["min_price"],
                    pct_empty=selected["pct_empty"],
                    discount_pct=selected["discount_pct"],
                    discounted_price=selected["discounted_price"],
                    status="suggested"
                )

                # Retrieve the newly created slot
                new_slot = get_slots_by_status("suggested")[-1]

                approve_slot(new_slot["id"])

                st.success(
                    "Your discounted slot is now available "
                    "to students!"
                )

                st.rerun()

            except Exception as e:

                st.error(f"Could not publish slot: {e}")


# --------------------------------------------------
# EXISTING SLOT MANAGEMENT
# --------------------------------------------------

st.divider()

st.header("4. Manage your offers")

all_slots = get_all_slots()

if all_slots:

    slots_df = pd.DataFrame(all_slots)

    # Show status separately
    st.dataframe(
        slots_df[[
            "id",
            "business",
            "service",
            "day",
            "hour",
            "normal_price",
            "discount_pct",
            "discounted_price",
            "status"
        ]],
        use_container_width=True,
        hide_index=True
    )

else:

    st.info("No slots have been created yet.")


# --------------------------------------------------
# PENDING SUGGESTIONS
# --------------------------------------------------

suggested_slots = get_slots_by_status("suggested")

if suggested_slots:

    st.subheader("Pending approvals")

    for slot in suggested_slots:

        with st.container(border=True):

            col1, col2, col3 = st.columns([3, 2, 1])

            col1.write(
                f"**{slot['business']}**\n\n"
                f"{slot['service']} — "
                f"{slot['day']} at {slot['hour']:02d}:00"
            )

            col2.write(
                f"£{slot['discounted_price']:.2f} "
                f"({slot['discount_pct']}% off)"
            )

            if col3.button(
                "Approve",
                key=f"approve_{slot['id']}"
            ):

                approve_slot(slot["id"])

                st.success("Slot approved.")

                st.rerun()
