import json
from contextlib import nullcontext

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Count, Max
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, UpdateView

from .forms import BoardForm, CardForm, ColumnForm
from .models import Board, Card, Column


def get_board(user, board_id, *, lock=False):
    boards = Board.objects.filter(owner=user)
    if lock:
        boards = boards.select_for_update()
    return get_object_or_404(boards, pk=board_id)


def next_position(items):
    last = items.aggregate(position=Max("position"))["position"]
    return 0 if last is None else last + 1


@login_required
def board_index(request):
    boards = request.user.boards.annotate(card_count=Count("columns__cards"))
    return render(request, "boards/index.html", {"boards": boards})


@login_required
def board_detail(request, board_id):
    boards = request.user.boards.prefetch_related("columns__cards")
    board = get_object_or_404(boards, pk=board_id)
    return render(request, "boards/detail.html", {"board": board})


class BoardCreate(LoginRequiredMixin, CreateView):
    form_class = BoardForm
    template_name = "boards/form.html"
    extra_context = {"heading": "Pano oluştur", "action": "Pano oluştur"}

    @transaction.atomic
    def form_valid(self, form):
        form.instance.owner = self.request.user
        response = super().form_valid(form)
        self.object.columns.bulk_create([
            Column(board=self.object, title=title, position=position)
            for position, title in enumerate(("Yapılacak", "Devam ediyor", "Tamamlandı"))
        ])
        return response

    def get_success_url(self):
        return reverse("board_detail", args=[self.object.pk])


class BoardAccess(LoginRequiredMixin):
    http_method_names = ["get", "post", "head", "options"]

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()

        is_write = request.method == "POST"
        with transaction.atomic() if is_write else nullcontext():
            self.board = get_board(request.user, kwargs["board_id"], lock=is_write)
            return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        return super().get_context_data(board=self.board, **kwargs)

    def get_success_url(self):
        return reverse("board_detail", args=[self.board.pk])


class BoardEdit(BoardAccess, UpdateView):
    form_class = BoardForm
    template_name = "boards/form.html"
    extra_context = {"heading": "Panoyu düzenle", "action": "Kaydet", "delete_route": "board_delete"}

    def get_object(self, queryset=None):
        return self.board


class BoardDelete(BoardAccess, DeleteView):
    template_name = "boards/confirm_delete.html"
    success_url = reverse_lazy("home")
    extra_context = {"heading": "Panoyu sil", "detail": "Panonun tüm sütunları ve kartları da silinecek."}

    def get_object(self, queryset=None):
        return self.board

    def get_success_url(self):
        return str(self.success_url)


class ColumnCreate(BoardAccess, CreateView):
    form_class = ColumnForm
    template_name = "boards/form.html"
    extra_context = {"heading": "Sütun ekle", "action": "Sütun ekle"}

    def form_valid(self, form):
        form.instance.board = self.board
        form.instance.position = next_position(self.board.columns)
        return super().form_valid(form)


class ColumnEdit(BoardAccess, UpdateView):
    form_class = ColumnForm
    template_name = "boards/form.html"
    extra_context = {"heading": "Sütunu düzenle", "action": "Kaydet", "delete_route": "column_delete"}

    def get_queryset(self):
        return self.board.columns.all()


class ColumnDelete(BoardAccess, DeleteView):
    template_name = "boards/confirm_delete.html"
    extra_context = {"heading": "Sütunu sil", "detail": "Sütundaki tüm kartlar da silinecek."}

    def get_queryset(self):
        return self.board.columns.all()


class CardAccess(BoardAccess):
    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "board": self.board}


class CardCreate(CardAccess, CreateView):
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
    template_name = "boards/confirm_delete.html"
    extra_context = {"heading": "Kartı sil"}

    def get_queryset(self):
        return Card.objects.filter(column__board=self.board)


@login_required
@require_POST
@transaction.atomic
def move_card(request, board_id):
    board = get_board(request.user, board_id, lock=True)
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

    card.column = target
    for position, item in enumerate(target_cards):
        item.position = position
    Card.objects.bulk_update(updated, ["column", "position"])
    return JsonResponse({"position": card.position})


@login_required
@require_POST
@transaction.atomic
def move_column(request, board_id, pk):
    board = get_board(request.user, board_id, lock=True)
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
    return redirect("board_detail", board_id=board.pk)


@login_required
@require_POST
@transaction.atomic
def demo_board(request):
    board = Board.objects.create(
        owner=request.user,
        title="Web Sitesi Yenileme",
        description="İçerik, tasarım ve yayına hazırlık adımlarını tek panoda takip et.",
    )
    sample = {
        "Yapılacak": (
            ("Ana sayfa metnini güncelle", "Başlık ve tanıtım metni için yeni bir taslak hazırla."),
            ("Mobil ekranları kontrol et", "Menü, formlar ve düğmeleri dar ekranlarda gözden geçir."),
            ("Yayın kontrol listesini hazırla", ""),
        ),
        "Devam ediyor": (
            ("Yeni sayfa düzenini tasarla", "Önce masaüstü ve mobil taslakları yan yana değerlendir."),
            ("İçerik envanterini çıkar", ""),
        ),
        "Tamamlandı": (
            ("Proje kapsamını belirle", "Teslim tarihlerini ve sorumlulukları ekipçe kararlaştır."),
            ("Mevcut siteyi incele", ""),
        ),
    }
    for column_position, (title, cards) in enumerate(sample.items()):
        column = board.columns.create(title=title, position=column_position)
        column.cards.bulk_create([
            Card(column=column, title=title, description=description, position=position)
            for position, (title, description) in enumerate(cards)
        ])
    return redirect("board_detail", board_id=board.pk)
