from django import template
from django.utils import timezone
from django.utils.timesince import timesince

from boards.workspace import PORTRAITS, can_view_account_photo

register = template.Library()


@register.inclusion_tag("partials/avatar.html")
def avatar(name):
    initials = "".join(word[0] for word in name.split()[:2]).replace("i", "İ").upper()
    return {"name": name, "photo": PORTRAITS.get(name), "initials": initials}


@register.inclusion_tag("partials/avatar.html", takes_context=True)
def account_avatar(context, user):
    if user is None:
        return avatar("Silinmiş hesap")
    values = avatar(user.get_username())
    values["photo"] = None
    if getattr(user, "account_photo", None) is not None:
        permissions = context.render_context.setdefault("account_photo_permissions", {})
        if user.pk not in permissions:
            permissions[user.pk] = can_view_account_photo(context.get("user"), user)
        if permissions[user.pk]:
            values["photo_user_id"] = user.pk
    return values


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
