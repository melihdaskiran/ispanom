from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .models import Board, ChatMessage, Role, Workspace


class WorkspaceChatTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner, cls.editor, cls.viewer, cls.invited, cls.outsider = [
            get_user_model().objects.create_user(name)
            for name in ("Ada", "Deniz", "Ece", "Can", "Seda")
        ]
        cls.space = Workspace.objects.create(owner=cls.owner, name="Tasarım")
        cls.board = Board.objects.create(owner=cls.owner, space=cls.space, title="Sprint")
        cls.space.members.create(user=cls.editor, role=Role.EDITOR, accepted=True)
        cls.space.members.create(user=cls.viewer, role=Role.VIEWER, accepted=True)
        cls.space.members.create(user=cls.invited, role=Role.EDITOR)
        cls.url = reverse("space_chat", args=[cls.space.pk])
        cls.live = reverse("events")

    def test_chat_entry_points(self):
        self.client.force_login(self.viewer)
        for name, pk in (("space", self.space.pk), ("board_detail", self.board.pk),
                         ("board_team", self.board.pk)):
            with self.subTest(page=name):
                self.assertContains(self.client.get(reverse(name, args=[pk])), self.url)

    def test_editor_sends_message_visible_to_other_member(self):
        self.client.force_login(self.editor)
        response = self.client.post(self.url, {"body": "  Hazır\nBugün bakabilir misiniz?  ", "author": self.owner.pk},
                                    HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 204)
        message = ChatMessage.objects.get()
        self.assertEqual(message.author, self.editor)
        self.assertEqual(message.space, self.space)
        self.assertEqual(message.body, "Hazır\nBugün bakabilir misiniz?")
        viewer = Client()
        viewer.force_login(self.viewer)
        state = viewer.get(self.live, {"chat": self.space.pk, "once": 1}).json()
        self.assertEqual(state["chat"], {"latest": str(message.pk), "can_write": False})
        self.assertNotIn(message.body, str(state))
        fragment = viewer.get(self.url, {"messages": 1})
        self.assertContains(fragment, "Bugün bakabilir misiniz?")
        self.assertIn("no-store", fragment["Cache-Control"])

    def test_viewer_cannot_send_and_invalid_text_is_not_saved(self):
        self.client.force_login(self.viewer)
        self.assertContains(self.client.get(self.url), f'action="{self.url}" method="post" hidden')
        self.assertEqual(self.client.post(self.url, {"body": "Mesaj"}).status_code, 403)
        self.client.force_login(self.owner)
        for body in (" \n ", "a" * 2001):
            self.assertEqual(self.client.post(self.url, {"body": body}).status_code, 400)
        self.assertFalse(ChatMessage.objects.exists())

    def test_live_role_change_without_sending_a_message(self):
        self.client.force_login(self.viewer)
        query = {"chat": self.space.pk, "once": 1}
        self.assertEqual(self.client.get(self.live, query).json()["chat"], {"latest": "0", "can_write": False})
        self.space.members.filter(user=self.viewer).update(role=Role.EDITOR)
        self.assertEqual(self.client.get(self.live, query).json()["chat"], {"latest": "0", "can_write": True})

    def test_nonmembers_cannot_access_history_send_or_listen(self):
        ChatMessage.objects.create(space=self.space, author=self.owner, body="Özel mesaj")
        self.assertEqual(self.client.get(self.url).status_code, 302)
        for user in (self.outsider, self.invited):
            with self.subTest(user=user):
                self.client.force_login(user)
                self.assertEqual(self.client.get(self.url).status_code, 404)
                self.assertEqual(self.client.get(self.url, {"messages": 1, "before": 999}).status_code, 404)
                self.assertEqual(self.client.post(self.url, {"body": "Merhaba"}).status_code, 404)
                self.assertIsNone(self.client.get(self.live, {"chat": self.space.pk, "once": 1}).json()["chat"])
        self.space.members.filter(user=self.editor).delete()
        self.client.force_login(self.editor)
        self.assertEqual(self.client.get(self.url, {"messages": 1}).status_code, 404)
        self.assertIsNone(self.client.get(self.live, {"chat": self.space.pk, "once": 1}).json()["chat"])
        self.assertEqual(ChatMessage.objects.count(), 1)

    def test_csrf_and_plain_text(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        body = "<img src=x onerror=alert(1)>"
        self.assertEqual(client.post(self.url, {"body": body}).status_code, 403)
        token = client.get(self.url).cookies["csrftoken"].value
        self.assertRedirects(client.post(self.url, {"body": body}, HTTP_X_CSRFTOKEN=token), self.url)
        response = client.get(self.url)
        self.assertNotContains(response, body)
        self.assertContains(response, "&lt;img src=x onerror=alert(1)&gt;")

    def test_history_has_bounded_pages_and_excludes_other_spaces(self):
        self.client.force_login(self.owner)
        entries = ChatMessage.objects.bulk_create([
            ChatMessage(space=self.space, author=self.owner, body=f"Mesaj {i:02d}") for i in range(35)
        ])
        other = Workspace.objects.create(owner=self.owner, name="İkinci alan")
        ChatMessage.objects.create(space=other, author=self.owner, body="Diğer alana ait")
        latest = self.client.get(self.url)
        self.assertContains(latest, 'data-message="', count=30)
        self.assertContains(latest, "Mesaj 34")
        self.assertNotContains(latest, "Diğer alana ait")
        older = self.client.get(self.url, {"before": entries[5].pk})
        self.assertContains(older, 'data-message="', count=5)
        self.assertContains(older, "Mesaj 04")
        self.assertNotContains(older, "Mesaj 05")
        self.assertEqual(self.client.get(self.url, {"before": "9999999999999999999"}).status_code, 400)
