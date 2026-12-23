from datetime import timedelta

from django.conf import settings
from django.db import models


class Board(models.Model):
    space = models.ForeignKey("Workspace", on_delete=models.CASCADE, related_name="boards", null=True)
    revision = models.PositiveBigIntegerField(default=0)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="boards", null=True
    )
    guest_session = models.ForeignKey("sessions.Session", on_delete=models.CASCADE, null=True)
    title = models.CharField("Pano adı", max_length=120)
    description = models.TextField("Açıklama", blank=True, max_length=500)
    favorite = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-favorite", "-created_at", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(owner__isnull=False, guest_session__isnull=True)
                    | models.Q(owner__isnull=True, guest_session__isnull=False)
                ),
                name="board_has_one_owner",
            )
        ]

    def __str__(self):
        return self.title


class Column(models.Model):
    board = models.ForeignKey(Board, on_delete=models.CASCADE, related_name="columns")
    title = models.CharField("Sütun adı", max_length=80)
    position = models.PositiveIntegerField()

    class Meta:
        ordering = ["position", "pk"]

    def __str__(self):
        return self.title


class Card(models.Model):
    LABELS = [
        ("design", "Tasarım"),
        ("strategy", "Strateji"),
        ("content", "İçerik"),
        ("research", "Araştırma"),
        ("development", "Geliştirme"),
        ("marketing", "Pazarlama"),
    ]
    COVERS = [("0", "Forma"), ("1", "Lune"), ("2", "Düğüm"), ("3", "Bez çanta")]

    column = models.ForeignKey(
        Column, verbose_name="Sütun", on_delete=models.CASCADE, related_name="cards"
    )
    title = models.CharField("Kart adı", max_length=120)
    description = models.TextField("Açıklama", blank=True, max_length=2000)
    position = models.PositiveIntegerField()
    label = models.CharField("Etiket", choices=LABELS, blank=True, max_length=20)
    cover = models.CharField("Kapak", choices=COVERS, blank=True, max_length=1)
    version = models.PositiveBigIntegerField(default=0)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, related_name="tasks", null=True, blank=True,
        verbose_name="Sorumlu",
    )

    @property
    def responsible(self):
        return self.assigned_to.username if self.assigned_to_id else self.assignee

    assignee = models.CharField("Sorumlu", max_length=64, blank=True)
    PRIORITIES = [("urgent", "Acil"), ("high", "Yüksek"), ("normal", "Normal"), ("low", "Düşük")]
    priority = models.CharField("Öncelik", max_length=8, choices=PRIORITIES, blank=True)
    start_date = models.DateField("Başlangıç tarihi", blank=True, null=True)
    due_date = models.DateField("Son tarih", blank=True, null=True)
    RECURRENCES = [("daily", "Her gün"), ("weekly", "Her hafta"), ("monthly", "Her ay")]
    recurrence = models.CharField("Tekrar", max_length=7, choices=RECURRENCES, blank=True)
    recurrence_day = models.PositiveSmallIntegerField(null=True, editable=False)
    checklist = models.TextField("Kontrol listesi", blank=True, max_length=2000)

    class Meta:
        ordering = ["position", "pk"]

    @property
    def progress(self):
        steps = [step.strip() for step in self.checklist.splitlines() if step.strip()]
        completed = sum(step.startswith("[x] ") for step in steps)
        return f"{completed}/{len(steps)}" if steps else ""

    def __str__(self):
        return self.title


class Workspace(models.Model):
    revision = models.PositiveBigIntegerField(default=0)
    name = models.CharField("Çalışma alanı adı", max_length=80)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="owned_spaces")

    def __str__(self):
        return self.name

    def role_for(self, user):
        if self.owner_id == user.pk:
            return Role.ADMIN
        return self.members.filter(user=user, accepted=True).values_list("role", flat=True).first()


class Role(models.TextChoices):
    ADMIN = "admin", "Yönetici"
    EDITOR = "editor", "Editör"
    VIEWER = "viewer", "Görüntüleyici"


class Membership(models.Model):
    space = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=10, choices=Role.choices)
    accepted = models.BooleanField(default=False)
    invited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["space", "user"], name="one_membership_per_space")
        ]


class AccountPhoto(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="account_photo"
    )
    content = models.BinaryField()


class ChatMessage(models.Model):
    space = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="chat_messages")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    body = models.CharField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["space", "-id"])]


class BoardEvent(models.Model):
    board = models.ForeignKey(Board, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    guest = models.BooleanField(default=False)
    personal = models.BooleanField(default=False)
    card = models.ForeignKey(Card, on_delete=models.SET_NULL, null=True, related_name="+")
    action = models.CharField(max_length=80)
    title = models.CharField(max_length=120, blank=True)
    detail = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]
        indexes = [models.Index(fields=["board", "-id"])]

    @property
    def actor_name(self):
        if self.guest:
            return "Misafir"
        return self.actor.username if self.actor_id else "Silinmiş hesap"


class Activity(models.Model):
    card = models.ForeignKey(Card, on_delete=models.CASCADE, related_name="activity")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    body = models.TextField(max_length=2000, blank=True)
    filename = models.CharField(max_length=255, blank=True)
    size = models.PositiveIntegerField(default=0)
    attachment = models.BinaryField(null=True)

    class Meta:
        ordering = ["-pk"]


class Notification(models.Model):
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    card = models.ForeignKey(Card, on_delete=models.CASCADE, related_name="notifications")
    message = models.CharField(max_length=220)
    created_at = models.DateTimeField(auto_now_add=True)
    read = models.BooleanField(default=False)

    class Meta:
        ordering = ["-pk"]
        indexes = [models.Index(fields=["recipient", "read"])]


class WorkSession(models.Model):
    class Mode(models.TextChoices):
        CLOCK = "clock", "Kronometre"
        FOCUS = "focus", "Pomodoro"
        BREAK = "break", "Mola"

    LIMITS = {Mode.FOCUS: 25 * 60000, Mode.BREAK: 5 * 60000}

    card = models.ForeignKey(Card, on_delete=models.CASCADE, related_name="work_sessions")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True)
    guest_session = models.ForeignKey("sessions.Session", on_delete=models.CASCADE, null=True)
    mode = models.CharField(max_length=8, choices=Mode.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    # A paused session is still open, but has no running interval.
    running_since = models.DateTimeField(null=True)
    elapsed_ms = models.PositiveBigIntegerField(default=0)
    finished_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(user__isnull=False, guest_session__isnull=True)
                    | models.Q(user__isnull=True, guest_session__isnull=False)
                ),
                name="work_session_has_one_owner",
            ),
            models.UniqueConstraint(
                fields=["user"], condition=models.Q(finished_at=None), name="one_timer_per_user",
            ),
            models.UniqueConstraint(
                fields=["guest_session"], condition=models.Q(finished_at=None), name="one_timer_per_guest",
            ),
        ]

    @property
    def limit_ms(self):
        return self.LIMITS.get(self.mode)

    def duration_ms(self, now):
        duration = self.elapsed_ms
        if self.running_since:
            duration += max(0, (now - self.running_since) // timedelta(milliseconds=1))
        return min(duration, self.limit_ms) if self.limit_ms else duration

    def finish(self, now):
        self.elapsed_ms = self.duration_ms(now)
        self.running_since = None
        self.finished_at = now
        self.save(update_fields=["elapsed_ms", "running_since", "finished_at"])
