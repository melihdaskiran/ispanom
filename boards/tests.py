from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Board, Card


class BoardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create_user(username="sahip")
        cls.other = users.create_user(username="diger")
        cls.board = Board.objects.create(owner=cls.owner, title="İşler")
        cls.source = cls.board.columns.create(title="Yapılacak", position=0)
        cls.target = cls.board.columns.create(title="Tamamlandı", position=1)
        cls.first = cls.source.cards.create(title="Birinci", position=0)
        cls.second = cls.source.cards.create(title="İkinci", position=1)
        cls.third = cls.target.cards.create(title="Üçüncü", position=0)
        cls.other_board = Board.objects.create(owner=cls.other, title="Gizli pano")
        cls.other_column = cls.other_board.columns.create(title="Gizli sütun", position=0)

    def setUp(self):
        self.client.force_login(self.owner)

    def move_card(self, card, column, index):
        return self.client.post(
            reverse("card_move", args=[self.board.pk]),
            {"card": card.pk, "column": column.pk, "index": index},
            content_type="application/json",
        )

    def card_ids(self, column):
        return list(column.cards.values_list("pk", flat=True))

    def test_card_plan_is_saved_and_rendered(self):
        url = reverse("card_edit", args=[self.board.pk, self.first.pk])
        data = {"title": "Birinci", "column": self.source.pk, "priority": "urgent",
                "start_date": "2028-02-29", "due_date": "2028-03-02"}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        page = self.client.get(reverse("board_detail", args=[self.board.pk]))
        self.assertContains(page, 'data-priority="urgent"')
        self.assertContains(page, 'data-start="2028-02-29"')
        self.assertContains(page, 'data-date="2028-03-02"')

    def test_invalid_plan_does_not_overwrite_card(self):
        url = reverse("card_edit", args=[self.board.pk, self.first.pk])
        response = self.client.post(url, {
            "title": "Değişti", "column": self.source.pk, "priority": "invalid",
            "start_date": "2028-03-02", "due_date": "2028-03-01",
        })
        errors = response.context["form"].errors
        self.assertIn("priority", errors)
        self.assertIn("due_date", errors)
        self.first.refresh_from_db()
        self.assertEqual(self.first.title, "Birinci")

    def test_new_board_has_default_columns(self):
        response = self.client.post(reverse("board_create"), {"title": "Yeni pano"})
        board = self.owner.boards.get(title="Yeni pano")

        self.assertRedirects(response, reverse("board_detail", args=[board.pk]))
        self.assertEqual(
            list(board.columns.values_list("title", flat=True)),
            ["Yapılacak", "Devam ediyor", "Tamamlandı"],
        )

    def test_foreign_boards_and_cards_are_scoped_to_the_owner(self):
        response = self.client.get(reverse("board_index"))
        self.assertContains(response, self.board.title)
        self.assertNotContains(response, "Gizli pano")
        self.assertEqual(
            self.client.get(reverse("board_detail", args=[self.other_board.pk])).status_code,
            404,
        )
        edit_url = reverse("card_edit", args=[self.board.pk, self.first.pk])
        response = self.client.post(edit_url, {"title": "Birinci", "column": self.other_column.pk})
        self.assertTrue(response.context["form"].errors["column"])
        self.assertEqual(self.move_card(self.first, self.other_column, 0).status_code, 404)
        self.assertEqual(Card.objects.get(pk=self.first.pk).column, self.source)

        self.client.force_login(self.other)
        self.assertEqual(self.client.get(edit_url).status_code, 404)
        self.assertEqual(self.move_card(self.first, self.target, 0).status_code, 404)

    def test_move_persists_same_column_order(self):
        self.assertEqual(self.move_card(self.second, self.source, 0).json(), {"position": 0})
        self.assertEqual(self.card_ids(self.source), [self.second.pk, self.first.pk])

    def test_move_persists_order_in_both_columns(self):
        self.assertEqual(self.move_card(self.first, self.target, 0).json(), {"position": 0})
        self.assertEqual(self.card_ids(self.source), [self.second.pk])
        self.assertEqual(self.card_ids(self.target), [self.first.pk, self.third.pk])
        self.assertEqual(list(self.source.cards.values_list("position", flat=True)), [0])

    def test_move_checks_index_and_handles_stale_target_size(self):
        self.assertEqual(self.move_card(self.first, self.target, -1).status_code, 400)
        self.assertEqual(
            self.move_card(self.first, self.target, 10**100).json(),
            {"position": 1},
        )
        self.assertEqual(self.card_ids(self.target), [self.third.pk, self.first.pk])


class HomeTests(TestCase):
    def test_home_does_not_start_a_guest_workspace(self):
        response = self.client.get(reverse("home"))
        self.assertTemplateUsed(response, "home.html")
        self.assertContains(response, f'action="{reverse("demo_board")}"')
        self.assertFalse(Board.objects.exists())
        self.assertNotIn(settings.SESSION_COOKIE_NAME, self.client.cookies)


class GuestWorkspaceTests(TestCase):
    def setUp(self):
        self.board = self.client.post(reverse("demo_board"), follow=True).context["board"]

    def test_guests_cannot_access_or_change_each_others_boards(self):
        other = self.client_class()
        other_board = other.post(reverse("demo_board"), follow=True).context["board"]
        self.assertNotEqual(other_board, self.board)
        for name in ("board_detail", "board_favorite", "board_delete"):
            response = other.post(reverse(name, args=[self.board.pk]))
            self.assertEqual(response.status_code, 404)
        self.board.refresh_from_db()
        self.assertFalse(self.board.favorite)
        self.assertEqual(self.client.post(reverse("demo_board"), follow=True).context["board"], self.board)

    def test_demo_board_is_recreated_after_deletion(self):
        self.board.delete()

        response = self.client.post(reverse("demo_board"), follow=True)

        replacement = response.context["board"]
        self.assertEqual(replacement.title, "Tasarım Stüdyosu")
        self.assertEqual(self.client.session["sample_id"], replacement.pk)

    def test_signup_keeps_edits_and_detaches_boards_from_the_guest_session(self):
        card = self.board.columns.first().cards.first()
        data = {
            "title": "Yeni kampanya", "column": card.column_id, "assignee": "Özge",
            "label": "marketing", "cover": "0", "checklist": "[x] Hedefler\nTakvim",
            "due_date": "2028-07-12",
        }
        edit = reverse("card_edit", args=[self.board.pk, card.pk])
        self.assertEqual(self.client.post(edit, data).status_code, 302)

        password = "design-example-37."
        response = self.client.post(reverse("signup"), {
            "username": "elif", "password1": password, "password2": password,
        })
        self.assertRedirects(response, reverse("login"))
        self.assertEqual(self.client.get(edit).status_code, 404)
        self.client.post(reverse("login"), {"username": "elif", "password": password})
        self.board.refresh_from_db()
        self.assertIsNone(self.board.guest_session_id)
        self.assertEqual(self.board.owner.username, "elif")
        card.refresh_from_db()
        self.assertEqual(card.title, data["title"])
        self.assertEqual(card.progress, "1/2")
        self.assertEqual(card.due_date.isoformat(), data["due_date"])
        self.assertContains(self.client.get(reverse("board_detail", args=[self.board.pk])), card.title)

    def test_login_transfers_only_the_current_session_when_requested(self):
        other = self.client_class()
        other_board = other.post(reverse("demo_board"), follow=True).context["board"]
        user = get_user_model().objects.create_user(username="deniz", password="example-pass")
        response = self.client.post(reverse("login"), {
            "username": user.username, "password": "example-pass", "import_boards": "on",
        })
        self.assertRedirects(response, reverse("board_index"))
        self.assertEqual(list(user.boards.all()), [self.board])
        self.assertEqual(other.post(reverse("demo_board"), follow=True).context["board"], other_board)

    def test_guest_edits_are_removed_with_the_session(self):
        self.client.session.flush()
        self.assertFalse(Board.objects.filter(pk=self.board.pk).exists())
