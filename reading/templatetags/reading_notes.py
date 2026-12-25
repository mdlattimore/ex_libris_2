import bleach
from django import template
from django.utils.safestring import mark_safe
from markdownx.utils import markdownify

register = template.Library()


@register.filter
def reading_markdown(value):
    """Keep formatting in path notes without trusting embedded HTML."""
    html = bleach.clean(
        markdownify(value or ""),
        tags=bleach.sanitizer.ALLOWED_TAGS | {
            "p", "br", "hr", "h1", "h2", "h3", "h4", "h5", "h6", "pre",
            "sup", "sub", "del", "img", "table", "thead", "tbody", "tr", "th", "td",
        },
        attributes={"a": ["href", "title"], "img": ["src", "alt", "title"]},
        strip=True,
    )
    return mark_safe(html)
