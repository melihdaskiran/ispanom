from calendar import monthrange
from datetime import date, timedelta

from django.db.models import Max
from django.utils import timezone

from .models import Card


def is_completed(title):
    # Match the planning view's Turkish lowercase comparison.
    return title.strip().replace("I", "ı").lower() == "tamamlandı"


def next_due(due, recurrence, today, anchor=None):
    """Return the first occurrence after both this card and today, skipping missed dates."""
    after = max(due, today)
    if recurrence == "monthly":
        day = anchor or due.day
        year, month = after.year, after.month
        if min(day, monthrange(year, month)[1]) <= after.day:
            if month == 12:
                if year == date.max.year:
                    return None
                year, month = year + 1, 1
            else:
                month += 1
        return date(year, month, min(day, monthrange(year, month)[1]))

    interval = {"daily": 1, "weekly": 7}[recurrence]
    days = interval - (after - due).days % interval
    if (date.max - after).days < days:
        return None
    return after + timedelta(days=days)


def repeat_if_completed(card):
    """Transfer the schedule to one new card inside the board write transaction."""
    if not card.recurrence or not card.due_date or not is_completed(card.column.title):
        return None

    columns = card.column.board.columns.all()
    destination = next((col for col in columns if not is_completed(col.title)), None)
    due = next_due(card.due_date, card.recurrence, timezone.localdate(), card.recurrence_day)
    if destination is None or due is None:
        return None

    # Consume the schedule once, even when a stale card instance is submitted again.
    consumed = Card.objects.filter(pk=card.pk, recurrence=card.recurrence).update(
        recurrence="", recurrence_day=None
    )
    if not consumed:
        return None

    last = destination.cards.aggregate(last=Max("position"))["last"]
    start = card.start_date + (due - card.due_date) if card.start_date else None
    successor = destination.cards.create(
        title=card.title,
        position=0 if last is None else last + 1,
        description=card.description,
        label=card.label,
        priority=card.priority,
        cover=card.cover,
        assignee=card.assignee,
        assigned_to_id=card.assigned_to_id,
        checklist="\n".join(line.strip().removeprefix("[x] ") for line in card.checklist.splitlines()),
        start_date=start,
        due_date=due,
        recurrence=card.recurrence,
        recurrence_day=(card.recurrence_day or card.due_date.day) if card.recurrence == "monthly" else None,
    )
    card.recurrence = ""
    card.recurrence_day = None
    return successor
