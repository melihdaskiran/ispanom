from django.conf import settings
from django.db import models


class Board(models.Model):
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
    assignee = models.CharField("Sorumlu", max_length=64, blank=True)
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
