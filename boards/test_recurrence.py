from datetime import date, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Board, Card, Role, Workspace
from .recurrence import next_due


class RecurrenceTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user("Elif")
        self.board = Board.objects.create(owner=self.owner, title="Ürün")
        self.done = self.board.columns.create(title="TAMAMLANDI", position=0)
        self.open = self.board.columns.create(title="Sırada", position=1)
        self.doing = self.board.columns.create(title="Devam", position=2)
        self.client.force_login(self.owner)

    def move(self, card, column):
        return self.client.post(
            reverse("card_move", args=[self.board.pk]),
            {"card": card.pk, "column": column.pk, "index": 0},
            content_type="application/json",
        )

    def test_weekly_move_skips_missed_weeks_and_copies_only_work(self):
        today = timezone.localdate()
        self.open.cards.create(title="Önceki", position=5)
        task = self.doing.cards.create(
            title="Rapor", description="Özet", assignee="Mert", cover="1",
            priority="high", label="design", position=0, recurrence="weekly",
            checklist="[x] Veri al\nPaylaş", start_date=today - timedelta(days=25),
            due_date=today - timedelta(days=23),
        )
        task.activity.create(author=self.owner, body="Önceki hafta")
        self.assertEqual(self.move(task, self.done).status_code, 200)
        task.refresh_from_db()
        self.assertEqual(task.recurrence, "")
        self.assertEqual(task.progress, "1/2")
        new = self.open.cards.get(title=task.title)
        self.assertEqual(new.position, 6)
        self.assertEqual(new.due_date, today + timedelta(days=5))
        self.assertEqual(new.start_date, today + timedelta(days=3))
        self.assertEqual(new.checklist, "Veri al\nPaylaş")
        self.assertFalse(new.activity.exists())
        self.assertEqual(new.recurrence, "weekly")
        for attr in ("description", "assignee", "cover", "priority", "label"):
            self.assertEqual(getattr(new, attr), getattr(task, attr))
        self.move(task, self.done)
        self.move(task, self.doing)
        self.move(task, self.done)
        self.assertEqual(Card.objects.filter(title=task.title).count(), 2)

    def test_daily_completion_in_editor_cannot_be_replayed(self):
        today = timezone.localdate()
        task = self.open.cards.create(title="Günlük kontrol", position=0)
        url = reverse("card_edit", args=[self.board.pk, task.pk])
        data = {
            "title": task.title, "column": self.done.pk, "recurrence": "daily",
            "due_date": today - timedelta(days=10),
        }
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertEqual(self.open.cards.get().due_date, today + timedelta(days=1))
        self.assertIn("recurrence", self.client.post(url, data).context["form"].errors)
        self.assertEqual(self.open.cards.count(), 1)

    @patch("boards.recurrence.timezone.localdate", return_value=date(2024, 1, 10))
    def test_monthly_anchor_survives_leap_february_and_resets_on_reschedule(self, _):
        task = self.open.cards.create(
            title="Ay sonu", position=0, due_date=date(2024, 1, 31), recurrence="monthly"
        )
        self.move(task, self.done)
        feb = self.open.cards.get()
        self.assertEqual(feb.due_date, date(2024, 2, 29))
        url = reverse("card_edit", args=[self.board.pk, feb.pk])
        data = {"column": self.done.pk, "title": "Kapanış", "recurrence": "monthly"}
        self.client.post(url, {**data, "due_date": feb.due_date})
        march = self.open.cards.get()
        self.assertEqual(march.due_date, date(2024, 3, 31))
        url = reverse("card_edit", args=[self.board.pk, march.pk])
        self.client.post(url, {**data, "due_date": "2024-03-20"})
        self.assertEqual(self.open.cards.get().due_date, date(2024, 4, 20))

    def test_incomplete_settings_rejected_and_repeat_can_be_disabled(self):
        url = reverse("card_create", args=[self.board.pk, self.open.pk])
        data = {"title": "Arşiv", "column": self.open.pk, "recurrence": "daily"}
        self.assertIn("due_date", self.client.post(url, data).context["form"].errors)
        data["due_date"] = timezone.localdate()
        self.assertEqual(self.client.post(url, data).status_code, 302)
        task = self.open.cards.get()
        edit = reverse("card_edit", args=[self.board.pk, task.pk])
        self.client.post(edit, {**data, "recurrence": ""})
        self.move(task, self.done)
        self.assertFalse(self.open.cards.exists())
        self.done.delete()
        self.assertIn("recurrence", self.client.post(url, data).context["form"].errors)

    def test_team_assignment_preserved_and_viewer_cannot_trigger_repeat(self):
        space = Workspace.objects.create(owner=self.owner, name="Ekip")
        viewer = get_user_model().objects.create_user("Ada")
        space.members.create(user=viewer, role=Role.VIEWER, accepted=True)
        self.board.space = space
        self.board.save()
        task = self.open.cards.create(
            title="Toplantı", position=0, assigned_to=self.owner, recurrence="daily",
            due_date=timezone.localdate(),
        )
        self.client.force_login(viewer)
        self.assertEqual(self.move(task, self.done).status_code, 403)
        self.assertFalse(self.done.cards.exists())
        self.client.force_login(self.owner)
        self.move(task, self.done)
        self.assertEqual(self.open.cards.get().assigned_to, self.owner)

    def test_date_boundaries(self):
        self.assertIsNone(next_due(date.max, "monthly", date.max))
        self.assertIsNone(next_due(date.max, "daily", date.max))
        self.assertEqual(next_due(date(2023, 12, 31), "monthly", date(2024, 2, 4)), date(2024, 2, 29))
