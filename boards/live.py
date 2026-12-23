"""Short, reconnecting SSE streams work on both Django's WSGI and ASGI servers."""
import asyncio
import json
import time

from asgiref.sync import sync_to_async
from django.core.handlers.asgi import ASGIRequest
from django.db.models import Exists, Max, OuterRef, Subquery
from django.http import JsonResponse, StreamingHttpResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .chat import WRITERS
from .models import ChatMessage
from .team import inbox_count
from .workspace import spaces_for, user_boards


def snapshot(request, board_id, space_id, chat_id=None):
    user = request.user
    state = {
        "count": inbox_count(user),
        "invite": user.memberships.filter(accepted=False).aggregate(last=Max("pk"))["last"],
        "latest": user.notifications.aggregate(last=Max("pk"))["last"],
    }
    if space_id:
        state["space"] = spaces_for(user).filter(pk=space_id).values_list("revision", flat=True).first()
    if board_id:
        state["revision"] = user_boards(request).filter(pk=board_id).values_list(
            "revision", flat=True
        ).first()
    if chat_id:
        latest = ChatMessage.objects.filter(space_id=OuterRef("pk")).order_by("-pk").values("pk")[:1]
        room = spaces_for(user).filter(pk=chat_id).annotate(
            latest=Subquery(latest), can_write=Exists(spaces_for(user, WRITERS).filter(pk=OuterRef("pk"))),
        ).values("latest", "can_write").first()
        if room is not None:
            room["latest"] = str(room["latest"] or 0)
        state["chat"] = room
    return state


def frames(read):
    previous = None
    for _ in range(15):
        data = read()
        yield encode(data, previous)
        previous = data
        time.sleep(1.5)


async def async_frames(read):
    previous = None
    for _ in range(15):
        data = await sync_to_async(read)()
        yield encode(data, previous)
        previous = data
        await asyncio.sleep(1.5)


def encode(data, previous):
    if data == previous:
        return ": keepalive\n\n"
    return f"retry: 1000\ndata: {json.dumps(data)}\n\n"


@never_cache
@require_GET
def events(request):
    if not request.user.is_authenticated:
        return JsonResponse({}, status=403)
    board_id = request.GET.get("board")
    space_id = request.GET.get("space")
    chat_id = request.GET.get("chat")
    if any(key and (len(key) > 18 or not key.isdecimal()) for key in (board_id, space_id, chat_id)):
        return JsonResponse({}, status=400)

    def read():
        return snapshot(request, board_id, space_id, chat_id)

    if "once" in request.GET:
        return JsonResponse(read())
    stream = async_frames if isinstance(request, ASGIRequest) else frames
    response = StreamingHttpResponse(stream(read), content_type="text/event-stream")
    response["X-Accel-Buffering"] = "no"
    return response
