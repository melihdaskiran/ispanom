from django.conf import settings
from django.db import models


class Board(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="boards")
    title = models.CharField("Pano adı", max_length=120)
    description = models.TextField("Açıklama", blank=True, max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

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
    column = models.ForeignKey(
        Column, verbose_name="Sütun", on_delete=models.CASCADE, related_name="cards"
    )
    title = models.CharField("Kart adı", max_length=120)
    description = models.TextField("Açıklama", blank=True, max_length=2000)
    position = models.PositiveIntegerField()

    class Meta:
        ordering = ["position", "pk"]

    def __str__(self):
        return self.title
