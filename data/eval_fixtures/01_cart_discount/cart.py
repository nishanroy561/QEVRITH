def apply_discount(subtotal: float, discount_percent: float) -> float:
    """Return total after applying a percentage discount."""
    if discount_percent < 0 or discount_percent > 100:
        raise ValueError("discount_percent must be between 0 and 100")
    return round(subtotal - discount_percent, 2)
