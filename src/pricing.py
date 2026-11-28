
"""
Pricing engine for FreePeriod.

Calculates suggested discounts based on historical slot occupancy
and the business's preferred maximum discount.
"""


def calculate_discount(
    pct_empty,
    normal_price,
    min_price,
    max_discount=60
):
    """
    Calculate a suggested discount for a booking slot.

    Parameters
    ----------
    pct_empty : float
        Historical proportion of slots that were empty (0 to 1).
    normal_price : float
        Normal price of the booking.
    min_price : float
        Minimum price accepted by the business.
    max_discount : int
        Maximum permitted discount percentage.

    Returns
    -------
    dict
        Suggested discount percentage and discounted price.
    """

    # Validate inputs
    pct_empty = max(0, min(1, float(pct_empty)))

    if normal_price <= 0:
        raise ValueError("Normal price must be positive.")

    if min_price < 0 or min_price > normal_price:
        raise ValueError(
            "Minimum price must be between zero and normal price."
        )

    if not 0 <= max_discount <= 100:
        raise ValueError(
            "Maximum discount must be between 0 and 100."
        )

    # Calculate initial discount
    suggested_discount = max_discount * pct_empty

    # Calculate discounted price
    discounted_price = normal_price * (
        1 - suggested_discount / 100
    )

    # Enforce business minimum price
    discounted_price = max(discounted_price, min_price)

    # Round to two decimal places
    discounted_price = round(discounted_price, 2)

    # Calculate actual discount after minimum price constraint
    actual_discount = round(
        (1 - discounted_price / normal_price) * 100
    )

    return {
        "discount_pct": actual_discount,
        "discounted_price": discounted_price
    }


def generate_price_recommendations(history, max_discount=60):
    """
    Generate discount recommendations for a DataFrame
    containing historical occupancy information.

    Parameters
    ----------
    history : DataFrame
        Historical occupancy information.

    max_discount : int
        Maximum discount percentage selected by the business.

    Expected columns:
        business, category, service, day, hour,
        pct_empty, normal_price, min_price

    Returns
    -------
    list
        List of recommended discounted booking slots.
    """

    recommendations = []

    for _, row in history.iterrows():

        pricing = calculate_discount(
            pct_empty=row["pct_empty"],
            normal_price=row["normal_price"],
            min_price=row["min_price"],
            max_discount=max_discount
        )

        recommendations.append({
            "business": row["business"],
            "category": row["category"],
            "service": row["service"],
            "day": row["day"],
            "hour": int(row["hour"]),
            "normal_price": float(row["normal_price"]),
            "min_price": float(row["min_price"]),
            "pct_empty": float(row["pct_empty"]),
            "discount_pct": pricing["discount_pct"],
            "discounted_price": pricing["discounted_price"]
        })

    return recommendations
