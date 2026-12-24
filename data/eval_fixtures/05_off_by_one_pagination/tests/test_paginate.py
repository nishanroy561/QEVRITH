from paginate import page_items


def test_first_page_slice() -> None:
    assert len(page_items([1, 2, 3, 4], page=1, page_size=2)) == 2


def test_second_page_slice() -> None:
    assert page_items([10, 20, 30, 40], page=1, page_size=2) == [10, 20]
    assert page_items([10, 20, 30, 40], page=2, page_size=2) == [30, 40]
