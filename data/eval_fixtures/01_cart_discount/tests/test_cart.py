from cart import apply_discount


def test_no_discount() -> None:
    assert apply_discount(50.0, 0.0) == 50.0


def test_percentage_discount() -> None:
    assert apply_discount(200.0, 10.0) == 180.0
