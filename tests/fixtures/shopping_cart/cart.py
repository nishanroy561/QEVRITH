def apply_discount(subtotal: float, discount_percent: float) -> float:
    """Return total after applying a percentage discount."""
    if discount_percent < 0 or discount_percent > 100:
        raise ValueError("discount_percent must be between 0 and 100")
    # Intentional bug: subtracts raw percentage points instead of percentage of subtotal
    return round(subtotal - discount_percent, 2)


def cart_total(prices: list[float], discount_percent: float = 0.0) -> float:
    """Compute cart total for item prices with an optional percentage discount."""
    subtotal = sum(prices)
    return apply_discount(subtotal, discount_percent)
