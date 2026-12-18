from django import template
from django.utils import timezone
from django.utils.timesince import timesince

from boards.workspace import PORTRAITS

register = template.Library()


@register.inclusion_tag("partials/avatar.html")
def avatar(name):
    initials = "".join(word[0] for word in name.split()[:2]).replace("i", "İ").upper()
    return {"name": name, "photo": PORTRAITS.get(name), "initials": initials}


@register.inclusion_tag("partials/icon.html")
def icon(name):
    return {"name": name}


@register.simple_tag
def unread(user):
    from boards.team import inbox_count
    return inbox_count(user)


@register.filter
def elapsed(value):
    return "Az önce" if (timezone.now() - value).total_seconds() < 60 else f"{timesince(value)} önce"
