from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import ChatMessage, Role
from .workspace import spaces_for

PAGE_SIZE = 30
WRITERS = (Role.ADMIN, Role.EDITOR)


class MessageForm(forms.ModelForm):
    class Meta:
        model = ChatMessage
        fields = ["body"]
        labels = {"body": "Mesaj"}
        widgets = {"body": forms.Textarea(attrs={"rows": 2, "placeholder": "Ekibine bir mesaj yaz…"})}
        error_messages = {"body": {
            "required": "Bir mesaj yaz.",
            "max_length": "Mesaj en fazla 2.000 karakter olabilir.",
        }}


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def room(request, pk):
    if request.method == "POST":
        form = MessageForm(request.POST)
        with transaction.atomic():
            space = get_object_or_404(spaces_for(request.user).select_for_update(), pk=pk)
            if space.role_for(request.user) not in WRITERS:
                raise PermissionDenied
            if form.is_valid():
                message = form.save(commit=False)
                message.space = space
                message.author = request.user
                message.save()
                if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                    return HttpResponse(status=204)
                return redirect("space_chat", pk)
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return HttpResponseBadRequest(form.errors["body"][0], content_type="text/plain")
    else:
        form = MessageForm()
        space = get_object_or_404(spaces_for(request.user), pk=pk)

    before = request.GET.get("before", "")
    if before and (not before.isascii() or not before.isdecimal() or len(before) > 19 or int(before) >= 2**63):
        return HttpResponseBadRequest("Geçersiz mesaj imleci.")
    history = ChatMessage.objects.filter(space=space, space__in=spaces_for(request.user))
    if before:
        history = history.filter(pk__lt=int(before))
    latest = list(history.select_related("author__account_photo").defer("author__account_photo__content")
                  .order_by("-pk")[:PAGE_SIZE + 1])
    messages = latest[:PAGE_SIZE]
    context = {
        "space": space,
        "messages_in_chat": reversed(messages),
        "latest": messages[0].pk if messages else 0,
        "older": messages[-1].pk if len(latest) > PAGE_SIZE else None,
        "past": bool(before),
        "form": form,
        "can_write": space.role_for(request.user) in WRITERS,
    }
    template = "team/chat_messages.html" if request.GET.get("messages") == "1" else "team/chat.html"
    return render(request, template, context, status=400 if request.method == "POST" else 200)
