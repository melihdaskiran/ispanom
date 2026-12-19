from datetime import datetime, timezone

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils.timezone import override

from .models import Board, BoardEvent, Role, Workspace


class BoardHistoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner, cls.editor, cls.viewer = [
            get_user_model().objects.create_user(name) for name in ("Ali", "Ayşe", "Emre")
        ]
        cls.space = Workspace.objects.create(name="Tasarım", owner=cls.owner)
        cls.space.members.create(user=cls.editor, role=Role.EDITOR, accepted=True)
        cls.member = cls.space.members.create(user=cls.viewer, role=Role.VIEWER, accepted=True)
        cls.board = Board.objects.create(title="Lansman", owner=cls.owner, space=cls.space)
        cls.column = cls.board.columns.create(title="Plan", position=0)
        cls.card = cls.column.cards.create(title="Mobil tasarım", position=0)
        cls.url = reverse("board_history", args=[cls.board.pk])

    def test_move_records_actor_and_title_even_after_card_and_actor_deletion(self):
        self.client.force_login(self.editor)
        target = self.board.columns.create(title="Kontrol", position=1)
        self.client.post(
            reverse("card_move", args=[self.board.pk]),
            {"card": self.card.pk, "column": target.pk, "index": 0},
            content_type="application/json",
        )
        self.client.force_login(self.viewer)
        response = self.client.get(self.url)
        self.assertContains(response, self.editor.username)
        self.assertContains(response, self.card.title)
        link = reverse("card_edit", args=[self.board.pk, self.card.pk])
        self.assertContains(response, link)
        self.assertEqual(self.client.post(self.url).status_code, 405)
        self.card.delete()
        self.editor.delete()
        response = self.client.get(self.url)
        self.assertContains(response, "Silinmiş hesap")
        self.assertContains(response, self.card.title)
        self.assertNotContains(response, link)
        self.member.delete()
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_guest_events_are_session_scoped_and_escape_titles(self):
        board = self.client.post(reverse("demo_board"), follow=True).context["board"]
        column = board.columns.first()
        url = reverse("card_create", args=[board.pk, column.pk])
        self.client.post(url, {"title": "<b>Deneme</b>", "column": column.pk})
        history = reverse("board_history", args=[board.pk])
        response = self.client.get(history)
        self.assertContains(response, "Misafir")
        self.assertContains(response, "&lt;b&gt;Deneme&lt;/b&gt;")
        other = self.client_class()
        other.post(reverse("demo_board"))
        self.assertEqual(other.get(history).status_code, 404)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_private_history_is_not_shared_with_workspace(self):
        self.client.force_login(self.owner)
        private = Board.objects.create(title="Kişisel", owner=self.owner)
        url = reverse("board_history", args=[private.pk])
        self.client.post(reverse("column_create", args=[private.pk]), {"title": "Gizli taslak"})
        self.client.post(reverse("column_delete", args=[private.pk, private.columns.get().pk]))
        self.client.post(reverse("share", args=[self.space.pk]), {"board": private.pk})
        self.assertContains(self.client.get(url), "Gizli taslak")
        self.client.force_login(self.viewer)
        self.assertNotContains(self.client.get(url), "Gizli taslak")

    def test_history_excludes_comment_text_and_upload_details(self):
        self.client.force_login(self.editor)
        url = reverse("post_activity", args=[self.board.pk, self.card.pk])
        self.client.post(url, {"body": "Özel mesaj", "attachment": SimpleUploadedFile("secret.txt", b"data")})
        response = self.client.get(self.url)
        self.assertContains(response, self.card.title)
        self.assertNotContains(response, "Özel mesaj")
        self.assertNotContains(response, "secret.txt")

    def test_failed_edits_are_not_recorded(self):
        self.client.force_login(self.viewer)
        url = reverse("card_edit", args=[self.board.pk, self.card.pk])
        self.assertEqual(self.client.post(url).status_code, 403)
        self.client.force_login(self.editor)
        self.client.post(url, {"title": ""})
        self.assertFalse(self.board.events.exists())

    def test_history_paginates_newest_first(self):
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(self.url), "Henüz hareket yok")
        BoardEvent.objects.bulk_create([
            BoardEvent(board=self.board, actor=self.owner, action=f"Hareket {i:02d}") for i in range(26)
        ])
        first = self.client.get(self.url)
        self.assertContains(first, "Hareket 25")
        self.assertNotContains(first, "Hareket 00")
        self.assertContains(first, "?sayfa=2")
        self.assertContains(self.client.get(self.url, {"sayfa": 2}), "Hareket 00")

    @override("Europe/Istanbul")
    def test_day_heading_and_time_follow_local_timezone(self):
        self.client.force_login(self.owner)
        event = self.board.events.create(actor=self.owner, action="Pano oluşturuldu")
        self.board.events.filter(pk=event.pk).update(
            created_at=datetime(2026, 1, 31, 22, 30, tzinfo=timezone.utc)
        )
        response = self.client.get(self.url)
        self.assertContains(response, "1 Şubat 2026")
        self.assertContains(response, "01:30")
        self.assertContains(response, "TSİ")
