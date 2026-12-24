from slugify import slugify


def test_simple_slug() -> None:
    assert slugify("hello world") == "hello-world"


def test_collapses_spaces_and_strips_edges() -> None:
    assert slugify("  Hello   World  ") == "hello-world"
