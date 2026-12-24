def slugify(text: str) -> str:
    """Convert text to a lowercase hyphen-separated slug."""
    return text.lower().replace(" ", "-")
