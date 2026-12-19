from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Board, Role, WorkSession, Workspace


class TimerTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create_user("Selin", password="example-pass")
        cls.editor = users.create_user("Sami")
        cls.viewer = users.create_user("Burcu")
        cls.space = Workspace.objects.create(owner=cls.owner, name="Stüdyo")
        cls.member = cls.space.members.create(user=cls.editor, role=Role.EDITOR, accepted=True)
        cls.space.members.create(user=cls.viewer, role=Role.VIEWER, accepted=True)
        board = Board.objects.create(space=cls.space, owner=cls.owner, title="Projeler")
        column = board.columns.create(title="Plan", position=0)
        cls.card = column.cards.create(title="Afiş", position=0)
        cls.other = column.cards.create(title="Dergi", position=1)
        cls.url = reverse("timer")
        cls.manage = reverse("member", args=[cls.space.pk, cls.member.pk])

    def setUp(self):
        self.client.force_login(self.owner)
        clock = patch("boards.timers.timezone.now", return_value=timezone.now())
        self.clock = clock.start()
        self.addCleanup(clock.stop)

    def advance(self, **kwargs):
        self.clock.return_value += timedelta(**kwargs)

    def start(self, mode="clock", *, card=None, client=None):
        response = (client or self.client).post(self.url, {
            "action": "start", "card": (card or self.card).pk, "mode": mode,
        })
        self.assertEqual(response.status_code, 200)
        return response.json()["active"]["id"]

    def action(self, action, session, **data):
        return self.client.post(self.url, {
            "action": action, "session": session, "card": self.card.pk, **data,
        })

    def test_pause_resume_and_reports_use_only_server_time(self):
        session = self.start()
        self.advance(seconds=10)
        state = self.action("pause", session, elapsed_ms=999999).json()
        self.assertTrue(state["active"]["paused"])
        self.assertEqual(state["active"]["elapsed"], 10000)
        self.assertEqual(state["report"]["total"], 0)
        self.advance(hours=1)
        self.assertEqual(self.client.get(self.url).json()["active"], state["active"])
        self.assertFalse(self.action("resume", session).json()["active"]["paused"])
        self.advance(seconds=7, milliseconds=500)
        state = self.action("finish", session, duration=1).json()
        self.assertIsNone(state["active"])
        self.assertEqual(state["report"]["total"], 17500)
        self.assertEqual(state["report"]["recent"][0]["duration"], 17500)
        self.assertEqual(self.client.get(self.url, {"card": self.other.pk}).json()["report"]["total"], 0)

    def test_countdowns_cap_late_expiry_and_exclude_breaks(self):
        focus = self.start("focus")
        self.advance(minutes=1)
        self.assertIsNotNone(self.action("expire", focus).json()["active"])
        self.advance(hours=3)
        state = self.action("expire", focus).json()
        self.assertIsNone(state["active"])
        self.assertEqual(state["report"]["rounds"], 1)
        self.assertEqual(state["report"]["total"], 25 * 60000)
        rest = self.start("break")
        self.advance(minutes=8)
        self.assertEqual(self.action("expire", rest).json()["report"], state["report"])
        self.assertEqual(WorkSession.objects.get(pk=rest).elapsed_ms, 5 * 60000)
        partial = self.start("focus")
        self.advance(minutes=4)
        report = self.action("finish", partial).json()["report"]
        self.assertEqual(report["total"], 29 * 60000)
        self.assertEqual(report["rounds"], 1)

    def test_expired_timer_does_not_block_a_new_session(self):
        previous = self.start("focus")
        self.advance(hours=2)
        self.start("clock", card=self.other)
        self.assertEqual(WorkSession.objects.get(pk=previous).elapsed_ms, 1500000)
        report = self.client.get(self.url, {"card": self.card.pk}).json()["report"]
        self.assertEqual(report["rounds"], 1)

    def test_recent_work_is_limited_and_latest_first(self):
        for seconds in (1, 2, 3, 4):
            session = self.start()
            self.advance(seconds=seconds)
            self.action("finish", session)
        report = self.client.get(self.url, {"card": self.card.pk}).json()["report"]
        self.assertEqual(report["total"], 10000)
        self.assertEqual([item["duration"] for item in report["recent"]], [4000, 3000, 2000])

    def test_conflicting_tab_cannot_change_the_wrong_session(self):
        first = self.start()
        self.assertEqual(self.action("resume", first).status_code, 400)
        self.assertEqual(self.action("finish", first, card=self.other.pk).status_code, 409)
        self.action("pause", first)
        self.assertEqual(self.action("pause", first).status_code, 400)
        self.assertEqual(self.action("start", first, card=self.other.pk, mode="focus").status_code, 409)
        self.action("finish", first)
        second = self.start()
        self.assertEqual(self.action("finish", first).status_code, 409)
        self.assertEqual(self.client.get(self.url).json()["active"]["id"], second)

    def test_invalid_requests_and_viewer_are_rejected(self):
        self.assertEqual(Client().get(self.url).status_code, 403)
        for invalid in ("", "-1", "foo", "9" * 30):
            self.assertEqual(self.client.get(self.url, {"card": invalid}).status_code, 400)
        self.assertEqual(self.action("start", "", mode="fake").status_code, 400)
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(self.url, {"card": self.card.pk}).status_code, 403)
        self.assertEqual(self.action("start", "", mode="clock").status_code, 403)
        self.assertFalse(WorkSession.objects.exists())

    def test_session_and_report_are_private_even_on_shared_cards(self):
        first = self.start()
        self.advance(minutes=1)
        editor = Client()
        editor.force_login(self.editor)
        self.assertIsNone(editor.get(self.url).json()["active"])
        second = self.start(client=editor)
        self.assertEqual(self.action("finish", second).status_code, 409)
        self.action("finish", first)
        state = editor.get(self.url, {"card": self.card.pk}).json()
        self.assertEqual(state["active"]["id"], second)
        self.assertEqual(state["report"]["total"], 0)

    def test_demotion_and_removal_close_the_members_timer(self):
        editor = Client()
        editor.force_login(self.editor)
        for change, status in [({"role": Role.VIEWER}, 403), ({"action": "remove"}, 404)]:
            with self.subTest(change=change):
                self.client.post(self.manage, {"role": Role.EDITOR})
                session = self.start(client=editor)
                self.advance(seconds=9)
                self.assertEqual(self.client.post(self.manage, change).status_code, 302)
                self.assertIsNone(editor.get(self.url).json()["active"])
                self.assertEqual(editor.get(self.url, {"card": self.card.pk}).status_code, status)
                saved = WorkSession.objects.get(pk=session)
                self.assertIsNotNone(saved.finished_at)
                self.assertEqual(saved.elapsed_ms, 9000)

    def test_guest_import_finishes_guest_work_but_keeps_account_timer(self):
        active = self.start()
        guest = Client()
        board = guest.post(reverse("demo_board"), follow=True).context["board"]
        task = board.columns.first().cards.first()
        session = self.start(card=task, client=guest)
        self.assertEqual(self.client.get(self.url, {"card": task.pk}).status_code, 404)
        self.assertEqual(guest.get(self.url, {"card": self.card.pk}).status_code, 404)
        self.advance(minutes=4)
        guest.post(reverse("login"), {
            "username": self.owner.username, "password": "example-pass", "import_boards": "on",
        })
        state = guest.get(self.url, {"card": task.pk}).json()
        self.assertEqual(state["active"]["id"], active)
        self.assertEqual(state["report"]["total"], 240000)
        saved = WorkSession.objects.get(pk=session)
        self.assertEqual(saved.user, self.owner)
        self.assertIsNone(saved.guest_session_id)
        self.assertIsNotNone(saved.finished_at)

    def test_guests_cannot_control_each_others_sessions(self):
        guest = Client()
        board = guest.post(reverse("demo_board"), follow=True).context["board"]
        task = board.columns.first().cards.first()
        session = self.start(card=task, client=guest)
        other = Client()
        other.post(reverse("demo_board"))
        self.assertIsNone(other.get(self.url).json()["active"])
        response = other.post(self.url, {"action": "finish", "card": task.pk, "session": session})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(guest.get(self.url).json()["active"]["id"], session)
        guest.session.flush()
        self.assertFalse(WorkSession.objects.filter(pk=session).exists())
