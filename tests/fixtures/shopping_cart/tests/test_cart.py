from cart import cart_total


def test_cart_total_no_discount() -> None:
    assert cart_total([25.0, 25.0], discount_percent=0.0) == 50.0


def test_cart_total_percentage_discount() -> None:
    assert cart_total([100.0, 100.0], discount_percent=10.0) == 180.0
