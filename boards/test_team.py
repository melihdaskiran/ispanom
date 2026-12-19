import json

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .models import Activity, Board, Role, Workspace


class TeamTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner, cls.editor, cls.viewer, cls.other = [
            get_user_model().objects.create_user(name) for name in ("Ada", "Emir", "Ece", "Oya")
        ]
        cls.space = Workspace.objects.create(name="Stüdyo", owner=cls.owner)
        cls.member = cls.space.members.create(user=cls.editor, role=Role.EDITOR, accepted=True)
        cls.space.members.create(user=cls.viewer, role=Role.VIEWER, accepted=True)
        cls.board = Board.objects.create(space=cls.space, owner=cls.owner, title="Ortak")
        cls.private = Board.objects.create(owner=cls.owner, title="Kişisel")
        cls.column = cls.board.columns.create(title="İşler", position=0)
        cls.card = cls.column.cards.create(title="Çekim", position=0)
        cls.detail = reverse("board_detail", args=[cls.board.pk])
        cls.edit = reverse("card_edit", args=[cls.board.pk, cls.card.pk])
        cls.activity = reverse("post_activity", args=[cls.board.pk, cls.card.pk])
        cls.invite = reverse("invite", args=[cls.space.pk])
        cls.manage = reverse("member", args=[cls.space.pk, cls.member.pk])
        cls.live = reverse("events") + f"?board={cls.board.pk}"

    def setUp(self):
        self.client.force_login(self.owner)

    def test_create_space_share_personal_and_create_team_board(self):
        self.client.post(reverse("spaces"), {"name": "Çizim"})
        space = Workspace.objects.get(name="Çizim", owner=self.owner)
        self.assertContains(self.client.get(reverse("space", args=[space.pk])), "Kişisel")
        self.client.post(reverse("share", args=[space.pk]), {"board": self.private.pk})
        self.assertTrue(space.boards.filter(pk=self.private.pk).exists())
        self.client.post(reverse("board_create"), {"space": space.pk, "title": "Pano"})
        self.assertEqual(space.boards.get(title="Pano").columns.count(), 3)

    def test_member_cannot_access_private_boards_or_share_into_foreign_space(self):
        self.client.force_login(self.editor)
        response = self.client.get(reverse("board_index"))
        self.assertContains(response, self.board.title)
        self.assertNotContains(response, "Kişisel")
        self.assertEqual(self.client.get(reverse("board_detail", args=[self.private.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("share", args=[self.space.pk]),
                                          {"board": self.private.pk}).status_code, 404)
        response = self.client.post(reverse("board_create"), {"space": self.space.pk, "title": "X"})
        self.assertTrue(response.context["form"].errors["space"])

    def test_invite_requires_recipient_consent_and_cannot_be_replayed(self):
        for _ in range(2):
            self.client.post(self.invite, {"username": self.other.username, "role": Role.EDITOR})
        invite = self.other.memberships.get()
        url = reverse("respond", args=[invite.pk])
        self.assertEqual(self.client.post(url, {"action": "accept"}).status_code, 404)
        self.client.force_login(self.other)
        self.assertContains(self.client.get(reverse("inbox")), "Stüdyo")
        self.assertEqual(self.client.get(self.detail).status_code, 404)
        self.assertIsNone(self.client.get(self.live + "&once").json()["revision"])
        self.assertEqual(self.client.post(url, {"action": "accept"}).status_code, 302)
        self.assertEqual(self.client.post(url, {"action": "accept"}).status_code, 404)
        self.assertEqual(self.client.get(self.detail).status_code, 200)

    def test_decline_and_cancel(self):
        data = {"username": self.other.username, "role": Role.VIEWER}
        self.client.post(self.invite, data)
        pk = self.other.memberships.get().pk
        self.client.post(reverse("member", args=[self.space.pk, pk]), {"action": "remove"})
        self.assertFalse(self.other.memberships.exists())
        self.client.post(self.invite, data)
        self.client.force_login(self.other)
        url = reverse("respond", args=[self.other.memberships.get().pk])
        self.client.post(url, {"action": "decline"})
        self.assertFalse(self.other.memberships.exists())

    def test_viewer_cannot_write_even_by_direct_post(self):
        self.client.force_login(self.viewer)
        self.assertContains(self.client.get(self.edit), "Kart ayrıntıları")
        self.assertNotContains(self.client.get(self.detail), 'id="new-card"')
        for route, args in [
            ("board_delete", []), ("board_edit", []), ("board_favorite", []),
            ("column_create", []), ("column_move", [self.column.pk]),
            ("column_edit", [self.column.pk]), ("column_delete", [self.column.pk]),
            ("card_create", [self.column.pk]), ("card_edit", [self.card.pk]),
            ("card_delete", [self.card.pk]), ("card_move", []), ("post_activity", [self.card.pk]),
        ]:
            with self.subTest(route=route):
                url = reverse(route, args=[self.board.pk, *args])
                self.assertEqual(self.client.post(url).status_code, 403)

    def test_admin_can_manage_but_only_owner_grants_admin_role(self):
        self.client.post(self.manage, {"role": Role.ADMIN})
        self.client.force_login(self.editor)
        self.assertEqual(self.client.get(reverse("board_edit", args=[self.board.pk])).status_code, 200)
        data = {"username": "Oya", "role": Role.ADMIN}
        self.assertEqual(self.client.post(self.invite, data).status_code, 403)
        self.client.post(self.invite, {**data, "role": Role.VIEWER})
        self.assertEqual(self.other.memberships.get().role, Role.VIEWER)
        self.assertEqual(self.client.post(self.manage, {"role": Role.EDITOR}).status_code, 403)

    def test_editor_can_assign_only_actual_members(self):
        self.client.force_login(self.editor)
        self.assertEqual(self.client.post(self.invite).status_code, 404)
        self.assertEqual(self.client.post(reverse("board_delete", args=[self.board.pk])).status_code, 403)
        data = {"title": "Plan", "column": self.column.pk, "version": 0}
        response = self.client.post(self.edit, {**data, "assigned_to": self.other.pk})
        self.assertTrue(response.context["form"].errors["assigned_to"])
        self.client.post(self.edit, {**data, "assigned_to": self.owner.pk})
        self.card.refresh_from_db()
        self.assertEqual(self.card.assigned_to, self.owner)
        self.assertEqual(self.owner.notifications.get().card_id, self.card.pk)
        self.assertContains(self.client.get(self.detail), 'data-assignee="Ada"')

    def test_stale_edit_will_not_overwrite_another_users_work(self):
        data = {"title": "Yeni", "column": self.column.pk, "version": 0}
        self.client.post(self.edit, data)
        self.client.force_login(self.editor)
        for version in [0, ""]:
            response = self.client.post(self.edit, {**data, "title": "Eski", "version": version})
            self.assertContains(response, "Kart değişti")
        self.card.refresh_from_db()
        self.assertEqual(self.card.title, "Yeni")

    def test_activity_is_private_and_removal_revokes_access(self):
        self.card.assigned_to = self.editor
        self.card.save()
        self.client.post(self.activity, {
            "body": "<script>test</script>",
            "attachment": SimpleUploadedFile("ek.txt", b"sample"),
        })
        entry = Activity.objects.get()
        download = reverse("download", args=[entry.pk])
        self.assertFalse(self.owner.notifications.exists())
        self.client.force_login(self.viewer)
        self.assertContains(self.client.get(self.edit), "&lt;script&gt;test&lt;/script&gt;")
        response = self.client.get(download)
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertEqual(b"".join(response.streaming_content), b"sample")
        self.client.force_login(self.owner)
        self.client.post(self.manage, {"action": "remove"})
        self.card.refresh_from_db()
        self.assertIsNone(self.card.assigned_to_id)
        self.assertFalse(self.editor.notifications.exists())
        for user in [self.editor, self.other]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(download).status_code, 404)
            self.assertEqual(self.client.get(self.detail).status_code, 404)

    def test_reject_empty_or_oversize_activity(self):
        payload = SimpleUploadedFile("large", b"x" * (5 * 1024 * 1024 + 1))
        for data in [{"body": "  "}, {"attachment": payload}]:
            response = self.client.post(self.activity, data, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
            self.assertEqual(response.status_code, 400)
        self.assertFalse(Activity.objects.exists())

    def test_live_stream_and_inbox(self):
        self.client.post(self.activity, {"body": "Öneri"})
        self.client.force_login(self.editor)
        stream = self.client.get(self.live)
        self.assertEqual(stream["Content-Type"], "text/event-stream")
        data = json.loads(next(iter(stream.streaming_content)).split(b"data: ")[1])
        stream.close()
        self.assertEqual(data["revision"], 1)
        self.assertEqual(data["count"], 1)
        self.assertContains(self.client.get(reverse("inbox")), "Ada yorum yaptı")
        self.client.post(reverse("inbox"))
        self.assertEqual(self.client.get(self.live + "&once").json()["count"], 0)
        self.assertFalse(self.viewer.notifications.get().read)
