from django import template

register = template.Library()


@register.filter
def stars(value):
    n = max(0, min(5, round(value or 0)))
    return "★" * n + "☆" * (5 - n)

@register.filter
def hue(value):
    """A stable number from 0 to 5 for any text, used to give each book and group its own color."""
    return sum(map(ord, str(value))) % 6