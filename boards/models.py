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
