"""
DownTime: presenter tools.

- clear_marketplace(): empty start for the live demo (keeps student and business accounts)
- load_sample_marketplace(): fills DownTime with deals from several businesses,
  priced with the same formula as the dashboard (how often empty x max discount)
"""

from pathlib import Path

import pandas as pd

from src.database import add_slot, clear_slots, get_all_slots

HISTORY = Path(__file__).resolve().parent.parent / "data" / "booking_history.csv"
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]
MAX_DISCOUNT = 40       # same default as the business dashboard slider
DEALS_PER_BUSINESS = 4  # the emptiest weekday slots for each business


def clear_marketplace():
    clear_slots()


def load_sample_marketplace():
    """Add sample deals. Skips any slot that already exists. Returns how many were added."""
    history = pd.read_csv(HISTORY)
    history = history[history["day"].isin(WEEKDAYS) & history["hour"].between(9, 17)]

    stats = (
        history.groupby(["business", "category", "service", "day", "hour", "normal_price", "min_price"])["booked"]
        .mean()
        .reset_index()
    )
    stats["pct_empty"] = 1 - stats["booked"]

    existing = {(s["business"], s["day"], s["hour"], s["service"]) for s in get_all_slots()}
    added = 0

    for business, rows in stats.groupby("business"):
        for _, r in rows.sort_values("pct_empty", ascending=False).head(DEALS_PER_BUSINESS).iterrows():
            key = (r["business"], r["day"], int(r["hour"]), r["service"])
            if key in existing or r["pct_empty"] < 0.5:
                continue
            discount = int(5 * round(r["pct_empty"] * MAX_DISCOUNT / 5))
            price = max(round(r["normal_price"] * (1 - discount / 100), 2), r["min_price"])
            add_slot(
                business=r["business"],
                category=r["category"],
                service=r["service"],
                day=r["day"],
                hour=int(r["hour"]),
                normal_price=float(r["normal_price"]),
                min_price=float(r["min_price"]),
                pct_empty=float(r["pct_empty"]),
                discount_pct=discount,
                discounted_price=price,
                status="approved",
            )
            existing.add(key)
            added += 1
    return added
