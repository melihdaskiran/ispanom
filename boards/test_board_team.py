from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Board, Role, Workspace


class BoardTeamTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner, cls.editor, cls.other = [
            get_user_model().objects.create_user(name) for name in ("Aylin", "Deniz", "Beril")
        ]
        cls.space = Workspace.objects.create(owner=cls.owner, name="Stüdyo")
        cls.space.members.create(user=cls.editor, role=Role.EDITOR, accepted=True)
        cls.board = Board.objects.create(owner=cls.owner, space=cls.space, title="Lansman")
        cls.private = Board.objects.create(owner=cls.owner, title="Kişisel")
        cls.detail = reverse("board_detail", args=[cls.board.pk])
        cls.team = reverse("board_team", args=[cls.board.pk])
        cls.setup_url = reverse("board_team", args=[cls.private.pk])
        cls.invite = reverse("invite", args=[cls.space.pk])
        cls.leave = reverse("leave_space", args=[cls.space.pk])

    def setUp(self):
        self.client.force_login(self.owner)

    def test_guest_team_setup_is_session_scoped_and_requires_an_account(self):
        guest = self.client_class()
        detail = guest.post(reverse("demo_board"), follow=True)
        board = detail.context["board"]
        url = reverse("board_team", args=[board.pk])
        self.assertContains(detail, url)
        self.assertContains(guest.get(url), reverse("signup"))
        self.assertEqual(self.client_class().get(url).status_code, 404)
        guest.post(url, {"name": "Takım", "confirm": "on"})
        board.refresh_from_db()
        self.assertIsNone(board.space_id)
        self.assertEqual(Workspace.objects.count(), 1)

    def test_personal_board_can_start_a_team_without_an_invite(self):
        detail = self.client.get(reverse("board_detail", args=[self.private.pk]))
        self.assertContains(detail, self.setup_url)
        response = self.client.post(self.setup_url, {"name": "Tasarım", "confirm": "on"})
        self.assertRedirects(response, self.setup_url)
        self.private.refresh_from_db()
        self.assertEqual(self.private.space.owner, self.owner)
        self.assertEqual(self.private.space.name, "Tasarım")
        self.assertFalse(self.private.space.members.exists())

    def test_setup_with_invite_keeps_board_private_until_acceptance(self):
        response = self.client.post(self.setup_url, {
            "name": "İçerik", "confirm": "on", "username": self.other.username, "role": Role.VIEWER,
        })
        self.assertRedirects(response, self.setup_url)
        self.private.refresh_from_db()
        invitation = self.private.space.members.get(user=self.other)
        self.assertEqual(invitation.role, Role.VIEWER)
        self.assertFalse(invitation.accepted)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.setup_url).status_code, 404)

    def test_invalid_setup_neither_creates_a_space_nor_shares_the_board(self):
        for data in [
            {"name": "Yeni"},
            {"name": "Yeni", "confirm": "on", "username": "Kayıtsız", "role": Role.EDITOR},
        ]:
            with self.subTest(data=data):
                self.client.post(self.setup_url, data)
                self.private.refresh_from_db()
                self.assertIsNone(self.private.space_id)
                self.assertEqual(Workspace.objects.count(), 1)
        self.client.force_login(self.editor)
        response = self.client.post(self.setup_url, {"name": "Yeni", "confirm": "on"})
        self.assertEqual(response.status_code, 404)

    def test_only_owned_spaces_can_receive_a_personal_board(self):
        foreign = Workspace.objects.create(owner=self.other, name="Başka alan")
        foreign.members.create(user=self.owner, role=Role.ADMIN, accepted=True)
        self.client.post(self.setup_url, {"space": foreign.pk, "confirm": "on"})
        self.private.refresh_from_db()
        self.assertIsNone(self.private.space_id)
        self.client.post(self.setup_url, {"space": self.space.pk, "confirm": "on"})
        self.private.refresh_from_db()
        self.assertEqual(self.private.space_id, self.space.pk)

    def test_invite_and_cancel_return_to_board_team(self):
        response = self.client.post(self.invite, {
            "username": self.other.username, "role": Role.EDITOR, "return_board": self.board.pk,
        })
        self.assertRedirects(response, self.team)
        invitation = self.other.memberships.get()
        manage = reverse("member", args=[self.space.pk, invitation.pk])
        response = self.client.post(manage, {"action": "cancel", "return_board": self.board.pk})
        self.assertRedirects(response, self.team)
        self.assertFalse(self.other.memberships.exists())

    def test_stale_cancel_does_not_revoke_accepted_membership(self):
        invite = self.space.members.create(user=self.other, role=Role.EDITOR)
        form = self.client.get(self.team)
        self.assertContains(form, 'value="cancel"')
        self.client.force_login(self.other)
        self.client.post(reverse("respond", args=[invite.pk]), {"action": "accept"})
        self.client.force_login(self.owner)
        url = reverse("member", args=[self.space.pk, invite.pk])
        self.client.post(url, {"action": "cancel", "role": Role.VIEWER})
        invite.refresh_from_db()
        self.assertTrue(invite.accepted)
        self.assertEqual(invite.role, Role.EDITOR)

    def test_editor_sees_members_but_not_pending_invites_or_invite_form(self):
        self.space.members.create(user=self.other, role=Role.VIEWER)
        self.assertContains(self.client.get(self.team), self.other.username)
        self.client.force_login(self.editor)
        response = self.client.get(self.team)
        self.assertContains(response, self.owner.username)
        self.assertNotContains(response, self.other.username)
        self.assertNotContains(response, self.invite)

    def test_acceptance_updates_visible_count_and_live_revision(self):
        pending = self.space.members.create(user=self.other, role=Role.VIEWER)
        detail = self.client.get(self.detail)
        self.assertContains(detail, self.team)
        self.assertEqual(detail.context["member_count"], 2)
        self.client.force_login(self.other)
        self.client.post(reverse("respond", args=[pending.pk]), {"action": "accept"})
        self.assertEqual(self.client.get(self.detail).context["member_count"], 3)
        live = self.client.get(reverse("events"), {"board": self.board.pk, "once": 1})
        self.assertGreater(live.json()["revision"], self.board.revision)

    def test_leave_requires_confirmed_membership_and_consent(self):
        self.space.members.create(user=self.other, role=Role.VIEWER)
        self.assertEqual(self.client.get(self.leave).status_code, 405)
        self.client.post(self.leave, {"confirm": "on"})
        self.assertTrue(self.owner.owned_spaces.filter(pk=self.space.pk).exists())
        self.client.force_login(self.other)
        self.client.post(self.leave, {"confirm": "on"})
        self.assertTrue(self.other.memberships.filter(accepted=False).exists())
        self.client.force_login(self.editor)
        self.client.post(self.leave)
        self.assertTrue(self.editor.memberships.filter(accepted=True).exists())

    def test_leaving_removes_assignments_and_revokes_access(self):
        column = self.board.columns.create(title="Plan", position=0)
        card = column.cards.create(title="Çekim", assigned_to=self.editor, position=0)
        self.client.force_login(self.editor)
        self.client.post(self.leave, {"confirm": "on"})
        card.refresh_from_db()
        self.assertIsNone(card.assigned_to_id)
        self.assertFalse(self.editor.memberships.exists())
        self.assertEqual(self.client.get(self.detail).status_code, 404)
        self.assertEqual(self.client.get(self.team).status_code, 404)
