from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe

from .workspace import user_boards


def record(request, board, action, *, card=None, title="", detail=""):
    """Snapshot titles, never the body of a comment, uploaded file or card."""
    if card is not None:
        if card.column.board_id != board.pk:
            raise ValueError("Card and history event must belong to the same board.")
        title = title or card.title
    guest = not request.user.is_authenticated
    return board.events.create(
        actor=None if guest else request.user,
        guest=guest,
        personal=board.space_id is None,
        card_id=card.pk if card else None,
        action=action,
        title=title,
        detail=detail[:255],
    )


@require_safe
def board_history(request, board_id):
    board = get_object_or_404(user_boards(request), pk=board_id)
    events = board.events.select_related("actor")
    # Sharing a personal board should not disclose previously deleted cards.
    if board.space_id and board.owner_id != request.user.pk:
        events = events.filter(personal=False)
    page = Paginator(events, 25).get_page(request.GET.get("sayfa"))
    return render(request, "boards/history.html", {"board": board, "page": page})
