def line_subtotal(unit_price: float, qty: int) -> float:
    """Compute line item subtotal before tax."""
    return round(unit_price * qty, 2)
