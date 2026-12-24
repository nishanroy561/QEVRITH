def clamp(value: int, low: int, high: int) -> int:
    """Clamp value into the inclusive range [low, high]."""
    if value < low:
        return high
    if value > high:
        return low
    return value
