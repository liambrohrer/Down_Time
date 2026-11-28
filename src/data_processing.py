
"""
Historical booking data processing for FreePeriod.

Reads historical booking records and calculates occupancy
for each business, service, day and time.
"""

import pandas as pd


REQUIRED_COLUMNS = [
    "business",
    "category",
    "service",
    "day",
    "hour",
    "booked",
    "normal_price",
    "min_price"
]


DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def process_booking_history(file):
    """
    Read a CSV file and calculate historical occupancy.

    Each row represents one booking opportunity.

    booked = 1: slot was booked
    booked = 0: slot was empty

    Returns a DataFrame containing one row per
    business, service, day and hour.
    """

    # Read CSV
    data = pd.read_csv(file)

    # Check required columns
    missing = [
        col for col in REQUIRED_COLUMNS
        if col not in data.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required columns: {', '.join(missing)}"
        )

    # Keep relevant columns
    data = data[REQUIRED_COLUMNS].copy()

    # Clean and validate data
    data["business"] = data["business"].astype(str).str.strip()
    data["category"] = data["category"].astype(str).str.strip()
    data["service"] = data["service"].astype(str).str.strip()
    data["day"] = data["day"].astype(str).str.strip()

    data["hour"] = pd.to_numeric(data["hour"], errors="coerce")
    data["booked"] = pd.to_numeric(data["booked"], errors="coerce")
    data["normal_price"] = pd.to_numeric(
        data["normal_price"], errors="coerce"
    )
    data["min_price"] = pd.to_numeric(
        data["min_price"], errors="coerce"
    )

    # Reject invalid rows
    data = data.dropna(subset=[
        "hour", "booked", "normal_price", "min_price"
    ])

    data = data[
        data["day"].isin(DAYS)
        & data["hour"].between(0, 23)
        & data["booked"].isin([0, 1])
        & (data["normal_price"] > 0)
        & (data["min_price"] >= 0)
        & (data["min_price"] <= data["normal_price"])
    ].copy()

    data["hour"] = data["hour"].astype(int)
    data["booked"] = data["booked"].astype(int)

    if data.empty:
        raise ValueError("No valid booking records found in the CSV.")

    # Group historical records by slot
    history = (
        data.groupby([
            "business",
            "category",
            "service",
            "day",
            "hour"
        ], as_index=False)
        .agg(
            booking_count=("booked", "size"),
            occupancy=("booked", "mean"),
            normal_price=("normal_price", "median"),
            min_price=("min_price", "median")
        )
    )

    # Calculate proportion of empty slots
    history["pct_empty"] = 1 - history["occupancy"]

    # Sort by day and time
    history["day_order"] = history["day"].map(
        {day: i for i, day in enumerate(DAYS)}
    )

    history = (
        history
        .sort_values(["business", "day_order", "hour"])
        .drop(columns="day_order")
        .reset_index(drop=True)
    )

    return history


def create_occupancy_summary(history):
    """
    Create a pivot table suitable for an occupancy heatmap.

    Rows: days
    Columns: hours
    Values: occupancy percentages
    """

    summary = history.pivot_table(
        index="day",
        columns="hour",
        values="occupancy",
        aggfunc="mean"
    )

    summary = summary.reindex(DAYS)

    return summary * 100
