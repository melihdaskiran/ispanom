from django import template

from boards.workspace import PORTRAITS

register = template.Library()


@register.inclusion_tag("partials/avatar.html")
def avatar(name):
    initials = "".join(word[0] for word in name.split()[:2]).replace("i", "İ").upper()
    return {"name": name, "photo": PORTRAITS.get(name), "initials": initials}


@register.inclusion_tag("partials/icon.html")
def icon(name):
    return {"name": name}
