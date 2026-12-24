from pricing import line_subtotal


def invoice_total(items: list[tuple[float, int]], tax_rate: float = 0.0) -> float:
    """Compute total invoice amount including tax_rate (e.g. 0.1 for 10%)."""
    subtotal = sum(line_subtotal(price, qty) for price, qty in items)
    return round(subtotal + tax_rate, 2)
