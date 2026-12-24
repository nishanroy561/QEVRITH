from validator import is_positive_even


def test_accepts_positive_even() -> None:
    assert is_positive_even(2) is True
    assert is_positive_even(4) is True


def test_rejects_zero_and_negative() -> None:
    assert is_positive_even(0) is False
    assert is_positive_even(-2) is False
