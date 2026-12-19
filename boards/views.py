import json
from contextlib import nullcontext

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Max, Prefetch
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, UpdateView

from .forms import BoardForm, CardForm, ColumnForm, NewBoardForm
from .history import record
from .models import Card, Column, Role
from .recurrence import repeat_if_completed
from .team import bump, bump_space, notify_team, thread
from .workspace import assign_owner, board_role, create_sample, user_boards


def get_board(request, board_id, *, lock=False):
    boards = user_boards(request)
    if lock:
        boards = boards.select_for_update()
    return get_object_or_404(boards, pk=board_id)


def next_position(items):
    last = items.aggregate(position=Max("position"))["position"]
    return 0 if last is None else last + 1


def home(request):
    return render(request, "home.html")


def board_index(request):
    boards = user_boards(request).select_related("space").annotate(card_count=Count("columns__cards"))
    return render(request, "boards/index.html", {"boards": boards})


def board_detail(request, board_id):
    cards = Card.objects.select_related("assigned_to").annotate(activity_count=Count("activity")).order_by("position", "pk")
    boards = user_boards(request).select_related("space").prefetch_related(
        Prefetch("columns__cards", queryset=cards)
    )
    board = get_object_or_404(boards, pk=board_id)
    people = dict.fromkeys(
        card.responsible for column in board.columns.all()
        for card in column.cards.all() if card.responsible
    )
    role = board_role(board, request.user)
    return render(request, "boards/detail.html", {
        "admin": role == Role.ADMIN,
        "editable": role in (Role.ADMIN, Role.EDITOR),
        "board": board,
        "people": list(people),
        "member_count": 1 + board.space.members.filter(accepted=True).count() if board.space_id else 0,
        "labels": Card.LABELS,
        "priorities": Card.PRIORITIES,
        "recent_boards": user_boards(request)[:5],
    })


@require_POST
@transaction.atomic
def favorite_board(request, board_id):
    board = get_board(request, board_id, lock=True)
    if board_role(board, request.user) != Role.ADMIN:
        raise PermissionDenied
    board.favorite = not board.favorite
    board.save(update_fields=["favorite"])
    record(request, board, "Pano favorilere eklendi" if board.favorite else "Pano favorilerden çıkarıldı",
           title=board.title)
    bump(board)
    return redirect("board_detail", board_id=board.pk)


class BoardCreate(CreateView):
    form_class = NewBoardForm
    template_name = "boards/form.html"
    extra_context = {"heading": "Pano oluştur", "action": "Pano oluştur"}

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "user": self.request.user}

    def get_initial(self):
        return {"space": self.request.GET.get("space")}

    @transaction.atomic
    def form_valid(self, form):
        assign_owner(form.instance, self.request)
        if space := form.cleaned_data.get("space"):
            bump_space(space.pk)
            form.instance.space = space
            form.instance.owner = space.owner
        response = super().form_valid(form)
        self.object.columns.bulk_create([
            Column(board=self.object, title=title, position=position)
            for position, title in enumerate(("Yapılacak", "Devam ediyor", "Tamamlandı"))
        ])
        record(self.request, self.object, "Pano oluşturuldu", title=self.object.title)
        messages.success(self.request, "Pano oluşturuldu.")
        return response

    def get_success_url(self):
        return reverse("board_detail", args=[self.object.pk])


class BoardAccess:
    admin_only = False
    readable = False
    event_action = None
    http_method_names = ["get", "post", "head", "options"]

    def dispatch(self, request, *args, **kwargs):
        is_write = request.method == "POST"
        with transaction.atomic() if is_write else nullcontext():
            self.board = get_board(request, kwargs["board_id"], lock=is_write)
            role = board_role(self.board, request.user)
            self.editable = role in (Role.ADMIN, Role.EDITOR)
            if self.admin_only and role != Role.ADMIN:
                raise PermissionDenied
            if not self.editable and (is_write or not self.readable):
                raise PermissionDenied
            response = super().dispatch(request, *args, **kwargs)
            if is_write and response.status_code == 302:
                if self.admin_only:
                    bump_space(self.board.space_id)
                if self.board.pk:
                    if self.event_action:
                        record(request, self.board, self.event_action, title=self.object.title)
                    bump(self.board)
                messages.success(request, self.success_message)
            return response

    def get_context_data(self, **kwargs):
        return super().get_context_data(board=self.board, **kwargs)

    def get_success_url(self):
        return reverse("board_detail", args=[self.board.pk])


class BoardEdit(BoardAccess, UpdateView):
    event_action = "Pano güncellendi"
    admin_only = True
    success_message = "Pano güncellendi."
    form_class = BoardForm
    template_name = "boards/form.html"
    extra_context = {"heading": "Panoyu düzenle", "action": "Kaydet", "delete_route": "board_delete"}

    def get_object(self, queryset=None):
        return self.board


class BoardDelete(BoardAccess, DeleteView):
    admin_only = True
    success_message = "Pano silindi."
    template_name = "boards/confirm_delete.html"
    success_url = reverse_lazy("board_index")
    extra_context = {"heading": "Panoyu sil", "detail": "Panonun tüm sütunları ve kartları da silinecek."}

    def get_object(self, queryset=None):
        return self.board

    def get_success_url(self):
        return str(self.success_url)


class ColumnCreate(BoardAccess, CreateView):
    event_action = "Sütun eklendi"
    success_message = "Sütun eklendi."
    form_class = ColumnForm
    template_name = "boards/form.html"
    extra_context = {"heading": "Sütun ekle", "action": "Sütun ekle"}

    def form_valid(self, form):
        form.instance.board = self.board
        form.instance.position = next_position(self.board.columns)
        return super().form_valid(form)


class ColumnEdit(BoardAccess, UpdateView):
    event_action = "Sütun güncellendi"
    success_message = "Sütun güncellendi."
    form_class = ColumnForm
    template_name = "boards/form.html"
    extra_context = {"heading": "Sütunu düzenle", "action": "Kaydet", "delete_route": "column_delete"}

    def get_queryset(self):
        return self.board.columns.all()


class ColumnDelete(BoardAccess, DeleteView):
    event_action = "Sütun silindi"
    success_message = "Sütun silindi."
    template_name = "boards/confirm_delete.html"
    extra_context = {"heading": "Sütunu sil", "detail": "Sütundaki tüm kartlar da silinecek."}

    def get_queryset(self):
        return self.board.columns.all()


def schedule_next(request, board, card):
    successor = repeat_if_completed(card)
    if successor:
        record(request, board, "Tekrarlayan kart oluşturuldu", card=successor,
               detail=successor.due_date.strftime("%d.%m.%Y"))
        if successor.assigned_to_id:
            notify_team(successor, board, request.user, "sana tekrarlayan bir kart atadı", assignment=True)
    return successor


class CardAccess(BoardAccess):
    def form_valid(self, form):
        card = form.instance
        creating = not card.pk
        card.version += 1
        if card.assigned_to_id:
            card.assignee = ""
        response = super().form_valid(form)
        if creating:
            record(self.request, self.board, "Kart eklendi", card=card, detail=card.column.title)
        elif "column" in form.changed_data:
            source = self.board.columns.get(pk=form.initial["column"])
            record(self.request, self.board, "Kart taşındı", card=card,
                   detail=f"{source.title} → {card.column.title}")
        else:
            fields = []
            for key in form.changed_data:
                if key == "version":
                    continue
                if key in ("description", "checklist") and (
                    form.initial[key].splitlines() == form.cleaned_data[key].splitlines()
                ):
                    continue
                fields.append(form.fields[key].label)
            if fields:
                record(self.request, self.board, "Kart güncellendi", card=card, detail=", ".join(fields))
        if schedule_next(self.request, self.board, card):
            messages.success(self.request, "Bir sonraki tekrar için kart oluşturuldu.")
        if card.assigned_to_id and "assigned_to" in form.changed_data:
            notify_team(card, self.board, self.request.user, "sana bir kart atadı", assignment=True)
        return response

    def get_context_data(self, **kwargs):
        people = Card.objects.filter(column__board=self.board).exclude(assignee="").order_by(
            "assignee"
        ).values_list("assignee", flat=True).distinct()
        context = super().get_context_data(people=people, editable=self.editable, **kwargs)
        if self.object:
            context["entries"] = thread(self.object)
            if not self.editable:
                context["heading"] = "Kart ayrıntıları"
        return context

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "board": self.board}


class CardCreate(CardAccess, CreateView):
    success_message = "Kart eklendi."
    form_class = CardForm
    template_name = "boards/form.html"
    extra_context = {"heading": "Kart ekle", "action": "Kart ekle"}

    def get_initial(self):
        column = get_object_or_404(self.board.columns, pk=self.kwargs["column_id"])
        return {"column": column.pk}

    def form_valid(self, form):
        form.instance.position = next_position(form.instance.column.cards)
        return super().form_valid(form)


class CardEdit(CardAccess, UpdateView):
    readable = True
    success_message = "Kart güncellendi."
    form_class = CardForm
    template_name = "boards/form.html"
    extra_context = {"heading": "Kartı düzenle", "action": "Kaydet", "delete_route": "card_delete"}

    def get_queryset(self):
        return Card.objects.filter(column__board=self.board)

    def form_valid(self, form):
        if "column" in form.changed_data:
            form.instance.position = next_position(form.instance.column.cards)
        return super().form_valid(form)


class CardDelete(BoardAccess, DeleteView):
    event_action = "Kart silindi"
    success_message = "Kart silindi."
    template_name = "boards/confirm_delete.html"
    extra_context = {"heading": "Kartı sil"}

    def get_queryset(self):
        return Card.objects.filter(column__board=self.board)


@require_POST
@transaction.atomic
def move_card(request, board_id):
    board = get_board(request, board_id, lock=True)
    if board_role(board, request.user) not in (Role.ADMIN, Role.EDITOR):
        raise PermissionDenied
    try:
        data = json.loads(request.body)
        card_id, column_id, index = (data[key] for key in ("card", "column", "index"))
    except (ValueError, TypeError, KeyError):
        return HttpResponseBadRequest()
    if any(type(value) is not int for value in (card_id, column_id, index)) or index < 0:
        return HttpResponseBadRequest()

    card = get_object_or_404(Card.objects.select_related("column"), pk=card_id, column__board=board)
    target = get_object_or_404(board.columns, pk=column_id)
    target_cards = list(target.cards.exclude(pk=card.pk))
    target_cards.insert(min(index, len(target_cards)), card)
    updated = target_cards
    if card.column_id != target.pk:
        source_cards = list(card.column.cards.exclude(pk=card.pk))
        for position, item in enumerate(source_cards):
            item.position = position
        updated = source_cards + target_cards

    source = card.column
    card.column = target
    card.version += 1
    for position, item in enumerate(target_cards):
        item.position = position
    Card.objects.bulk_update(updated, ["column", "position", "version"])
    result = {"position": card.position}
    if source != target:
        record(request, board, "Kart taşındı", card=card, detail=f"{source.title} → {target.title}")
        if schedule_next(request, board, card):
            result["repeated"] = True
    else:
        record(request, board, "Kart sırası değişti", card=card, detail=target.title)
    bump(board)
    return JsonResponse(result)


@require_POST
@transaction.atomic
def move_column(request, board_id, pk):
    board = get_board(request, board_id, lock=True)
    if board_role(board, request.user) not in (Role.ADMIN, Role.EDITOR):
        raise PermissionDenied
    direction = request.POST.get("direction")
    if direction not in ("left", "right"):
        return HttpResponseBadRequest()
    column = get_object_or_404(board.columns, pk=pk)
    columns = list(board.columns.all())
    index = columns.index(column)
    new_index = index - 1 if direction == "left" else index + 1
    if 0 <= new_index < len(columns):
        columns.insert(new_index, columns.pop(index))
        for position, item in enumerate(columns):
            item.position = position
        Column.objects.bulk_update(columns, ["position"])
        record(request, board, "Sütun taşındı", title=column.title, detail=f"{index + 1} → {new_index + 1}")
        bump(board)
    return redirect("board_detail", board_id=board.pk)


@require_POST
def demo_board(request):
    guest = not request.user.is_authenticated
    if guest:
        sample_id = request.session.get("sample_id")
        if sample_id and user_boards(request).filter(pk=sample_id).exists():
            return redirect("board_detail", board_id=sample_id)

    board = create_sample(request)
    if guest:
        request.session["sample_id"] = board.pk
    return redirect("board_detail", board_id=board.pk)
