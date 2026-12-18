"""Personal card timers. Only server timestamps contribute to recorded work."""
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import Card, Role, WorkSession
from .workspace import board_role, user_boards


def owner(request):
    if request.user.is_authenticated:
        return {"user": request.user}
    if request.session.get("guest_workspace") and request.session.session_key:
        return {"guest_session_id": request.session.session_key}
    raise PermissionDenied


def work_report(sessions, card):
    work = sessions.filter(card=card, finished_at__isnull=False).exclude(mode=WorkSession.Mode.BREAK)
    focus = WorkSession.Mode.FOCUS
    totals = work.aggregate(
        total=Sum("elapsed_ms", default=0),
        rounds=Count("id", filter=Q(mode=focus, elapsed_ms=WorkSession.LIMITS[focus])),
    )
    return {
        "card": card.pk, "title": card.title, "board": card.column.board.title,
        **totals,
        "recent": [
            {"mode": item.get_mode_display(), "duration": item.elapsed_ms, "date": item.created_at}
            for item in work.order_by("-id")[:3]
        ],
    }


def describe(timer, now):
    return {
        "id": timer.pk, "card": timer.card_id, "title": timer.card.title,
        "mode": timer.mode, "label": timer.get_mode_display(),
        "elapsed": timer.duration_ms(now), "limit": timer.limit_ms,
        "paused": timer.running_since is None,
    }


@never_cache
@require_http_methods(["GET", "POST"])
def timer(request):
    if request.method == "POST":
        with transaction.atomic():
            return timer_state(request, write=True)
    return timer_state(request, write=False)


def timer_state(request, *, write):
    identity = owner(request)
    sessions = WorkSession.objects.filter(**identity)
    boards = user_boards(request)
    active = sessions.filter(finished_at=None, card__column__board__in=boards)
    if write:
        active = active.select_for_update()
    current = active.select_related("card").first()
    card_id = request.POST.get("card") if write else request.GET.get("card")
    card = None
    if card_id is not None or write:
        if not card_id or not card_id.isdecimal() or len(card_id) > 18:
            return JsonResponse({}, status=400)
        card = get_object_or_404(Card.objects.select_related("column__board"), pk=card_id, column__board__in=boards)
        if board_role(card.column.board, request.user) not in (Role.ADMIN, Role.EDITOR):
            raise PermissionDenied

    now = timezone.now()
    if write:
        action = request.POST.get("action")
        if action == "start":
            mode = request.POST.get("mode")
            if mode not in WorkSession.Mode.values:
                return JsonResponse({}, status=400)
            if current:
                if current.limit_ms and current.duration_ms(now) == current.limit_ms:
                    current.finish(now)
                else:
                    return JsonResponse({"error": "Önce açık oturumu bitir."}, status=409)
            current = sessions.create(**identity, card=card, mode=mode, running_since=now)
        elif not current or current.card_id != card.pk or str(current.pk) != request.POST.get("session"):
            return JsonResponse({"error": "Zamanlayıcı başka bir sekmede değişti."}, status=409)
        elif action == "pause" and current.running_since:
            current.elapsed_ms = current.duration_ms(now)
            current.running_since = None
            current.save(update_fields=["elapsed_ms", "running_since"])
        elif action == "resume" and not current.running_since:
            current.running_since = now
            current.save(update_fields=["running_since"])
        elif action == "finish":
            current.finish(now)
            current = None
        elif action != "expire":
            return JsonResponse({}, status=400)

        # Hidden tabs can wake up late. Never charge work beyond a countdown.
        if current and current.limit_ms and current.duration_ms(now) == current.limit_ms:
            current.finish(now)
            current = None

    return JsonResponse({
        "active": describe(current, now) if current else None,
        "report": work_report(sessions, card) if card else None,
    })
