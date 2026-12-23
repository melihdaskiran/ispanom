from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import Board, Card, Role, WorkSession, Workspace


def spaces_for(user, roles=Role.values):
    if not user.is_authenticated:
        return Workspace.objects.none()
    accepted = user.memberships.filter(accepted=True, role__in=roles)
    return Workspace.objects.filter(Q(owner=user) | Q(pk__in=accepted.values("space_id")))


def participants(board):
    users = get_user_model().objects.filter(is_active=True)
    if not board.space_id:
        return users.filter(pk=board.owner_id)
    members = board.space.members.filter(accepted=True)
    return users.filter(Q(pk=board.space.owner_id) | Q(pk__in=members.values("user_id")))


def can_view_account_photo(viewer, account):
    if not viewer or not viewer.is_authenticated:
        return False
    return viewer.pk == account.pk or (
        account.is_active and spaces_for(viewer).filter(pk__in=spaces_for(account)).exists()
    )


def board_role(board, user):
    if not board.space_id:
        return Role.ADMIN
    return board.space.role_for(user)


def user_boards(request):
    if request.user.is_authenticated:
        return Board.objects.filter(
            Q(owner=request.user, space=None) | Q(space__in=spaces_for(request.user))
        )
    if request.session.get("guest_workspace"):
        return Board.objects.filter(guest_session_id=request.session.session_key, owner=None)
    return Board.objects.none()


def assign_owner(board, request):
    if request.user.is_authenticated:
        board.owner = request.user
        return
    if not request.session.get("guest_workspace"):
        request.session["guest_workspace"] = True
        # Guest boards expire with their database-backed Django session.
        request.session.save()
    board.guest_session_id = request.session.session_key


def claim_guest_boards(request, user):
    if request.session.get("guest_workspace"):
        # Import saved time without replacing an account's running timer.
        sessions = WorkSession.objects.filter(guest_session_id=request.session.session_key)
        for timer in sessions.filter(finished_at=None):
            timer.finish(timezone.now())
        sessions.update(user=user, guest_session=None)
        user_boards(request).update(owner=user, guest_session=None)
        del request.session["guest_workspace"]
        request.session.pop("sample_id", None)


PORTRAITS = {"Elif Kaya": 0, "Can Akın": 1, "Mina Güneş": 2, "Arda Yılmaz": 3}


@transaction.atomic
def create_sample(request):
    board = Board(title="Tasarım Stüdyosu")
    assign_owner(board, request)
    board.save()
    today = timezone.localdate()

    def task(title, label, person, days, *, duration=1, priority="", cover="", details="", steps=""):
        return Card(
            title=title, label=label, assignee=person, due_date=today + timedelta(days=days),
            start_date=today + timedelta(days=days - duration + 1), priority=priority,
            cover=cover, description=details, checklist=steps,
        )

    sample = {
        "Yapılacak": [
            task("Forma marka kimliği", "design", "Elif Kaya", 3, duration=3, cover="0",
                 details="Marka kitabı için logo, tipografi ve renk uygulamalarını hazırla.",
                 steps="[x] Brief\n[x] Renkler\nTipografi\nLogo\nSunum"),
            task("Rakip analizi", "research", "Can Akın", 5, duration=4,
                 details="Üç rakip markanın görsel dilini ve iletişim stratejisini karşılaştır."),
            task("Sosyal medya takvimi", "content", "Mina Güneş", 7, duration=3,
                 steps="[x] Tema seçimi\nİçerik planı\nYayın tarihleri"),
        ],
        "Devam ediyor": [
            task("Web sitesi arayüzü", "development", "Arda Yılmaz", 1, duration=6, priority="urgent",
                 details="Ana sayfa ve proje detaylarını mobil ekranlara uyarla.",
                 steps="[x] Akış\n[x] Menü\n[x] Kartlar\nMobil görünüm\nKontrol"),
            task("3D illüstrasyon serisi", "design", "Mina Güneş", 4, duration=7, cover="2",
                 details="Kampanya için üç renk varyasyonu oluştur."),
            task("Lansman metinleri", "content", "Elif Kaya", 6, duration=8,
                 details="E-posta ve web için kısa tanıtım metinlerini tamamla."),
        ],
        "İncelemede": [
            task("Lune ambalaj tasarımı", "design", "Can Akın", 2, duration=5, priority="high", cover="1",
                 details="Serum ve krem etiketlerinin baskı öncesi kontrollerini yap.",
                 steps="[x] Renk provası\n[x] Numune\nBaskı onayı"),
            task("Kampanya stratejisi", "strategy", "Elif Kaya", 3, duration=7,
                 details="Hedef kitle, kanal seçimi ve bütçe dağılımını gözden geçir."),
        ],
        "Tamamlandı": [
            task("Proje başlangıç toplantısı", "strategy", "Arda Yılmaz", -4,
                 steps="[x] Gündem\n[x] Görevler\n[x] Takvim"),
            task("Promosyon ürünleri", "marketing", "Mina Güneş", -2, duration=4, cover="3",
                 details="Bez çanta baskısının son halini tedarikçiyle paylaş."),
        ],
    }
    for position, (title, cards) in enumerate(sample.items()):
        column = board.columns.create(title=title, position=position)
        for index, card in enumerate(cards):
            card.column = column
            card.position = index
        Card.objects.bulk_create(cards)
    return board
