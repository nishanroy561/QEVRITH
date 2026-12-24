from invoice import invoice_total


def test_invoice_zero_tax() -> None:
    assert invoice_total([(25.0, 2), (50.0, 1)], tax_rate=0.0) == 100.0


def test_invoice_total_with_tax() -> None:
    assert invoice_total([(50.0, 2)], tax_rate=0.1) == 110.0
