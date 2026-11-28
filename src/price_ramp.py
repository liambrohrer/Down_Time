"""
DownTime: last-minute price ramp.

Each approved slot has a maximum discount (discount_pct, set by the pricing
engine and capped by the business). The closer the slot gets, the more of
that maximum the student gets:

    more than 3 days before   -> 20% of the maximum
    3 days before             -> 40%
    24 hours before           -> 60%
    6 hours before            -> 80%
    4 hours before            -> 100% (the full maximum)

So with a 50% maximum: 10%, 20%, 30%, 40%, then 50% in the last 4 hours.
The price never goes below the business's minimum price.
"""

from datetime import datetime, timedelta

from src.database import get_connection

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

# (hours before the slot, share of the maximum discount), closest first
RAMP = [
    (4, 1.0),
    (6, 0.8),
    (24, 0.6),
    (72, 0.4),
    (float("inf"), 0.2),
]

RAMP_LABELS = ["More than 3 days before", "3 days before", "24 hours before", "6 hours before", "4 hours before"]


def next_occurrence(day, hour, now):
    """The next time this weekly slot happens, after now."""
    days_ahead = (DAYS.index(day) - now.weekday()) % 7
    start = (now + timedelta(days=days_ahead)).replace(hour=hour, minute=0, second=0, microsecond=0)
    if start <= now:
        start += timedelta(days=7)
    return start


def share_of_max(hours_left):
    for limit, share in RAMP:
        if hours_left <= limit:
            return share
    return RAMP[-1][1]


def _round5(x):
    return int(5 * round(x / 5))


def price_at(normal_price, min_price, max_pct, share):
    """Discount % and price for a given share of the maximum discount."""
    pct = _round5(max_pct * share)
    if share > 0 and max_pct > 0:
        pct = max(pct, 5)
    price = max(round(normal_price * (1 - pct / 100), 2), min_price)
    pct = round((1 - price / normal_price) * 100)  # honest % if the minimum price kicked in
    return pct, price


def current_offer(slot, now=None):
    """
    The price a student pays for this slot right now.
    Returns pct, price, hours_left, starts_at, and what happens next (if anything).
    """
    now = now or datetime.now()
    starts_at = next_occurrence(slot["day"], slot["hour"], now)
    hours_left = (starts_at - now).total_seconds() / 3600
    share = share_of_max(hours_left)
    pct, price = price_at(slot["normal_price"], slot["min_price"], slot["discount_pct"], share)

    # Next step down in price, if there is one
    next_step = None
    for limit, s in sorted(RAMP, key=lambda r: r[0], reverse=True):
        if limit < hours_left and s > share:
            next_pct, next_price = price_at(slot["normal_price"], slot["min_price"], slot["discount_pct"], s)
            if next_price < price:
                next_step = {"hours_before": limit, "pct": next_pct, "price": next_price}
                break

    return {"pct": pct, "price": price, "hours_left": hours_left, "starts_at": starts_at, "next": next_step}


def schedule(normal_price, min_price, max_pct):
    """The full price schedule for one slot, for showing to a business."""
    rows = []
    shares = sorted(RAMP, key=lambda r: r[0], reverse=True)
    for label, (_, share) in zip(RAMP_LABELS, shares):
        pct, price = price_at(normal_price, min_price, max_pct, share)
        rows.append({"When": label, "Discount (%)": pct, "Student price": f"£{price:.2f}"})
    return rows


def lock_price(slot_id, pct, price):
    """Save the price the student actually booked at."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE slots SET discount_pct = ?, discounted_price = ? WHERE id = ? AND status = 'approved'",
            (pct, price, slot_id),
        )
