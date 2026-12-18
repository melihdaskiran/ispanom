from io import BytesIO

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F
from django.http import FileResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import ActivityForm, InviteForm
from .history import record
from .models import Activity, Board, Card, Notification, Role, WorkSession, Workspace
from .workspace import board_role, participants, spaces_for, user_boards


def bump(board):
    Board.objects.filter(pk=board.pk).update(revision=F("revision") + 1)


def bump_space(pk):
    if pk:
        Workspace.objects.filter(pk=pk).update(revision=F("revision") + 1)


def inbox_count(user):
    return user.notifications.filter(read=False).count() + user.memberships.filter(accepted=False).count()


@login_required
@transaction.atomic
def spaces(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        if 0 < len(name) <= 80:
            space = Workspace.objects.create(owner=request.user, name=name)
            return redirect("space", space.pk)
        messages.error(request, "1–80 karakterlik bir ad gir.")
    return render(request, "team/spaces.html", {"spaces": spaces_for(request.user).order_by("name")})


def admin_space(user, pk):
    return get_object_or_404(spaces_for(user, [Role.ADMIN]).select_for_update(), pk=pk)


@login_required
def space_detail(request, pk):
    space = get_object_or_404(spaces_for(request.user).select_related("owner"), pk=pk)
    admin = space.role_for(request.user) == Role.ADMIN
    members = space.members.select_related("user").order_by("-accepted", "user__username")
    roles = Role.choices if request.user == space.owner else Role.choices[1:]
    form = InviteForm()
    form.fields["role"].choices = roles
    return render(request, "team/space.html", {
        "space": space, "admin": admin, "roles": roles, "form": form,
        "members": members if admin else members.filter(accepted=True),
        "personal": request.user.boards.filter(space=None) if space.owner == request.user else [],
    })


@login_required
@require_POST
@transaction.atomic
def invite(request, pk):
    space = admin_space(request.user, pk)
    form = InviteForm(request.POST)
    if not form.is_valid():
        return HttpResponseBadRequest()
    role = form.cleaned_data["role"]
    if role == Role.ADMIN and space.owner_id != request.user.pk:
        raise PermissionDenied
    user = get_user_model().objects.filter(username=form.cleaned_data["username"], is_active=True).first()
    if not user:
        messages.error(request, "Bu kullanıcı adıyla kayıtlı bir hesap bulunamadı.")
    elif user == space.owner or space.members.filter(user=user).exists():
        messages.error(request, "Bu kişi zaten üye veya davetli.")
    else:
        space.members.create(user=user, role=role, invited_by=request.user)
        bump_space(pk)
        messages.success(request, "Davet kullanıcının bildirimlerine gönderildi.")
    return redirect("space", pk)


@login_required
@require_POST
@transaction.atomic
def respond(request, pk):
    membership = get_object_or_404(
        request.user.memberships.select_for_update(), pk=pk, accepted=False
    )
    action = request.POST.get("action")
    if action not in ("accept", "decline"):
        return HttpResponseBadRequest()
    bump_space(membership.space_id)
    if action == "accept":
        membership.accepted = True
        membership.save(update_fields=["accepted"])
        return redirect("space", membership.space_id)
    membership.delete()
    return redirect("inbox")


@login_required
@require_POST
@transaction.atomic
def change_member(request, pk, member_id):
    space = admin_space(request.user, pk)
    member = get_object_or_404(space.members.select_for_update(), pk=member_id)
    role = request.POST.get("role")
    if space.owner_id != request.user.pk and Role.ADMIN in (member.role, role):
        raise PermissionDenied
    removing = request.POST.get("action") == "remove"
    if removing or role == Role.VIEWER:
        timers = WorkSession.objects.filter(user=member.user, finished_at=None, card__column__board__space=space)
        for timer in timers:
            timer.finish(timezone.now())
    if removing:
        Card.objects.filter(column__board__space=space, assigned_to=member.user).update(
            assigned_to=None, version=F("version") + 1
        )
        member.user.notifications.filter(card__column__board__space=space).delete()
        member.delete()
        messages.success(request, "Üyelik veya davet kaldırıldı.")
    elif role in Role.values:
        member.role = role
        member.save(update_fields=["role"])
        messages.success(request, "Rol güncellendi.")
    else:
        return HttpResponseBadRequest()
    bump_space(pk)
    space.boards.update(revision=F("revision") + 1)
    return redirect("space", pk)


@login_required
@require_POST
@transaction.atomic
def share(request, pk):
    space = get_object_or_404(request.user.owned_spaces, pk=pk)
    board_id = request.POST.get("board", "")
    if not board_id.isdecimal() or len(board_id) > 18:
        return HttpResponseBadRequest()
    board = get_object_or_404(
        request.user.boards.select_for_update(), pk=board_id, space=None
    )
    bump_space(pk)
    board.space = space
    board.revision += 1
    board.save(update_fields=["space", "revision"])
    record(request, board, "Pano çalışma alanına taşındı", title=board.title)
    messages.success(request, "Pano çalışma alanına taşındı.")
    return redirect("board_detail", board.pk)


@login_required
def inbox(request):
    if request.method == "POST":
        request.user.notifications.filter(read=False).update(read=True)
        return redirect("inbox")
    return render(request, "team/inbox.html", {
        "invites": request.user.memberships.filter(accepted=False).select_related("space", "invited_by"),
        "alerts": request.user.notifications.filter(
            card__column__board__in=user_boards(request)
        ).select_related("card__column__board")[:100],
    })


def notify_team(card, board, actor, message, *, assignment=False):
    if assignment:
        recipients = [card.assigned_to_id]
    else:
        recipients = participants(board).values_list("pk", flat=True)
    Notification.objects.bulk_create([
        Notification(recipient_id=uid, card=card, message=f"{actor.username} {message}")
        for uid in recipients if uid and uid != actor.pk
    ])


def thread(card):
    return card.activity.select_related("author").defer("attachment")


@login_required
@require_POST
@transaction.atomic
def post_activity(request, board_id, pk):
    board = get_object_or_404(user_boards(request).select_for_update(), pk=board_id)
    if board_role(board, request.user) not in (Role.ADMIN, Role.EDITOR):
        raise PermissionDenied
    card = get_object_or_404(Card, pk=pk, column__board=board)
    form = ActivityForm(request.POST, request.FILES)
    ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if not form.is_valid():
        error = next(iter(form.errors.values()))[0]
        if ajax:
            return HttpResponseBadRequest(error, content_type="text/plain")
        messages.error(request, error)
    else:
        upload = form.cleaned_data["attachment"]
        card.activity.create(
            author=request.user, body=form.cleaned_data["body"],
            filename=upload.name if upload else "", size=upload.size if upload else 0,
            attachment=upload.read() if upload else None,
        )
        record(request, board, "Dosya eklendi" if upload else "Yorum eklendi", card=card)
        notify_team(card, board, request.user, "dosya ekledi" if upload else "yorum yaptı")
        bump(board)
        if ajax:
            return render(request, "team/thread.html", {"entries": thread(card)})
    return redirect("card_edit", board_id, pk)


@login_required
def download(request, pk):
    item = get_object_or_404(
        Activity, pk=pk, card__column__board__in=user_boards(request), attachment__isnull=False
    )
    response = FileResponse(
        BytesIO(item.attachment), as_attachment=True, filename=item.filename,
        content_type="application/octet-stream",
    )
    response["Cache-Control"] = "private, no-store"
    return response
