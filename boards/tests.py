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

    def test_new_board_has_default_columns(self):
        response = self.client.post(reverse("board_create"), {"title": "Yeni pano"})
        board = self.owner.boards.get(title="Yeni pano")

        self.assertRedirects(response, reverse("board_detail", args=[board.pk]))
        self.assertEqual(
            list(board.columns.values_list("title", flat=True)),
            ["Yapılacak", "Devam ediyor", "Tamamlandı"],
        )

    def test_foreign_boards_and_cards_are_scoped_to_the_owner(self):
        response = self.client.get(reverse("home"))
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
