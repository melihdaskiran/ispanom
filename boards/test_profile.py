from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse
from PIL import Image

from .models import AccountPhoto, Role, Workspace


def portrait():
    buffer = BytesIO()
    Image.new("RGB", (320, 256), "#4477aa").save(buffer, format="JPEG", exif=b"")
    return SimpleUploadedFile("portrait.jpg", buffer.getvalue(), content_type="image/jpeg")


class ProfileTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create_user("Elif", "elif@example.test", "Spring-tram-7659")
        cls.member = users.create_user("Mina", "mina@example.test")
        cls.invited = users.create_user("Arda", "arda@example.test")
        cls.space = Workspace.objects.create(name="Stüdyo", owner=cls.owner)
        cls.space.members.create(user=cls.member, role=Role.EDITOR, accepted=True)
        cls.space.members.create(user=cls.invited, role=Role.EDITOR)
        cls.url = reverse("profile")
        cls.photo_url = reverse("account_photo", args=[cls.owner.pk])

    def test_guest_is_redirected_and_authenticated_nav_exposes_profile(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.assertEqual(self.client.get(reverse("password_change")).status_code, 302)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(reverse("board_index")), self.url)

    def test_only_current_account_changes_and_duplicate_fields_are_rejected(self):
        self.client.force_login(self.owner)
        initial_hash = self.owner.password
        response = self.client.post(self.url, {
            "action": "details", "username": "ElifStüdyo", "email": "new@example.test",
            "id": self.member.pk, "is_staff": True, "password": "ignored",
        })
        self.assertRedirects(response, self.url)
        self.owner.refresh_from_db()
        self.member.refresh_from_db()
        self.assertEqual((self.owner.username, self.owner.email), ("ElifStüdyo", "new@example.test"))
        self.assertEqual(self.owner.password, initial_hash)
        self.assertFalse(self.owner.is_staff)
        self.assertEqual(self.member.username, "Mina")
        response = self.client.post(self.url, {
            "action": "details", "username": "MINA", "email": "MINA@example.test",
        })
        self.assertTrue(response.context["details"].errors["username"])
        self.assertTrue(response.context["details"].errors["email"])

    def test_password_change_validates_current_password_and_keeps_session(self):
        self.client.force_login(self.owner)
        url = reverse("password_change")
        data = {"new_password1": "Garden-river-64290", "new_password2": "Garden-river-64290"}
        invalid = self.client.post(url, {**data, "old_password": "Wrong"})
        self.assertTrue(invalid.context["form"].errors["old_password"])
        feedback = self.client.post(url, {**data, "old_password": "Spring-tram-7659"})
        self.assertRedirects(feedback, self.url)
        self.owner.refresh_from_db()
        self.assertTrue(self.owner.check_password(data["new_password1"]))
        self.assertFalse(self.owner.check_password("Spring-tram-7659"))
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_photo_is_reencoded_and_visible_only_to_owner_and_team(self):
        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(self.url, {"action": "photo", "photo": portrait()}), self.url)
        photo = self.client.get(self.photo_url)
        self.assertEqual(photo["Content-Type"], "image/png")
        self.assertIn("no-store", photo["Cache-Control"])
        self.assertEqual(photo["X-Content-Type-Options"], "nosniff")
        with Image.open(BytesIO(photo.content)) as image:
            self.assertEqual((image.format, image.size), ("PNG", (192, 192)))
        self.assertContains(self.client.get(self.url), self.photo_url)
        member = Client()
        member.force_login(self.member)
        self.assertEqual(member.get(self.photo_url).status_code, 200)
        member.force_login(self.invited)
        self.assertEqual(member.get(self.photo_url).status_code, 404)
        self.space.members.filter(user=self.member).delete()
        member.force_login(self.member)
        self.assertEqual(member.get(self.photo_url).status_code, 404)
        self.assertRedirects(self.client.post(self.url, {"action": "remove-photo"}), self.url)
        self.assertFalse(AccountPhoto.objects.exists())

    def test_invalid_and_oversize_photo_are_rejected(self):
        self.client.force_login(self.owner)
        for raw in (b"<svg xmlns='http://www.w3.org/2000/svg'/>", b"x" * (5 * 1024 * 1024 + 1)):
            upload = SimpleUploadedFile("portrait.png", raw, content_type="image/png")
            response = self.client.post(self.url, {"action": "photo", "photo": upload})
            self.assertTrue(response.context["photo"].errors)
        self.assertFalse(AccountPhoto.objects.exists())

    def test_pending_invitation_uses_initials_instead_of_inaccessible_photo(self):
        self.client.force_login(self.invited)
        self.assertRedirects(self.client.post(self.url, {"action": "photo", "photo": portrait()}), self.url)
        self.client.force_login(self.owner)
        space_url = reverse("space", args=[self.space.pk])
        photo_url = reverse("account_photo", args=[self.invited.pk])
        response = self.client.get(space_url)
        self.assertContains(response, 'title="Arda"')
        self.assertNotContains(response, photo_url)
        self.space.members.filter(user=self.invited).update(accepted=True)
        self.assertContains(self.client.get(space_url), photo_url)

    def test_changes_require_csrf_and_avatar_route_does_not_accept_post(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        self.assertEqual(client.post(self.url, {"action": "remove-photo"}).status_code, 403)
        token = client.get(self.url).cookies["csrftoken"].value
        self.assertEqual(client.post(self.photo_url, HTTP_X_CSRFTOKEN=token).status_code, 405)
