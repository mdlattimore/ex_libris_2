from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from requests import Timeout

from catalog.models import BookSet, BooksetImage, Volume


@override_settings(STORAGES={
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
})
class BookSetEntryTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="reader")
        self.client.force_login(self.user)
        self.create = reverse("bookset_create")

    def test_add_and_edit_members(self):
        one = Volume.objects.create(title="First")
        two = Volume.objects.create(title="Second")
        self.assertContains(self.client.get(reverse("bookset_list")), self.create)
        self.assertContains(self.client.get(self.create), 'name="members-0-volume"')
        response = self.client.post(self.create, {
            "title": "The Pair", "is_box_set": "on", "total_volumes": "2",
            "members-TOTAL_FORMS": 2, "members-INITIAL_FORMS": 0,
            "members-0-volume": one.pk, "members-0-number": 1,
            "members-1-volume": two.pk, "members-1-number": 2,
        })
        pair = BookSet.objects.get()
        self.assertRedirects(response, pair.get_absolute_url())
        self.assertTrue(pair.is_box_set)
        self.assertEqual(pair.volumes.count(), 2)
        edit = reverse("bookset_update", args=[pair.pk])
        self.assertContains(self.client.get(pair.get_absolute_url()), edit)
        self.assertContains(self.client.get(edit), 'name="members-0-original"')
        data = {
            "title": "Revised pair", "members-TOTAL_FORMS": 3, "members-INITIAL_FORMS": 2,
            "members-0-original": one.pk, "members-0-number": 3,
            "members-1-original": two.pk, "members-1-DELETE": "on",
        }
        stale = self.client.post(edit, {**data, "members-0-original": two.pk})
        self.assertContains(stale, "The set has changed")
        self.assertEqual(pair.volumes.count(), 2)
        self.assertRedirects(self.client.post(edit, data), pair.get_absolute_url())
        one.refresh_from_db()
        two.refresh_from_db()
        self.assertEqual(one.volume_number, 3)
        self.assertIsNone(two.book_set_id)
        self.assertIsNone(two.volume_number)
        self.assertEqual(Volume.objects.count(), 2)

    @patch("catalog.models.GoogleBooksProvider.lookup", side_effect=Timeout)
    def test_isbn_and_optional_cover(self, lookup):
        response = self.client.post(self.create, {"title": "1984", "isbn10": "0-306-40615-2"})
        bookset = BookSet.objects.get()
        self.assertRedirects(response, bookset.get_absolute_url())
        self.assertEqual(bookset.isbn13, "9780306406157")
        lookup.assert_called_once_with("0306406152")

    def test_conflicting_links_and_photos(self):
        other = BookSet.objects.create(title="Other")
        taken = Volume.objects.create(title="Taken", book_set=other)
        free = Volume.objects.create(title="Free")
        data = {"title": "New", "members-TOTAL_FORMS": 2, "members-INITIAL_FORMS": 0,
                "members-0-volume": free.pk, "members-1-volume": free.pk}
        self.assertContains(self.client.post(self.create, data), "already in the list")
        data["members-1-volume"] = taken.pk
        self.assertContains(self.client.post(self.create, data), "Select a valid choice")
        self.assertEqual(BookSet.objects.count(), 1)
        taken.refresh_from_db()
        self.assertEqual(taken.book_set_id, other.pk)
        photo = BooksetImage.objects.create(bookset=other)
        target = BookSet.objects.create(title="Target")
        edit = reverse("bookset_update", args=[target.pk])
        self.assertContains(self.client.post(edit, {"title": "Changed", "cover_image": photo.pk}),
                            "Select a valid choice")
        target.refresh_from_db()
        self.assertEqual(target.title, "Target")

    def test_sign_in_required(self):
        bookset = BookSet.objects.create(title="Sample")
        self.client.logout()
        for url in (self.create, reverse("bookset_update", args=[bookset.pk])):
            self.assertEqual(self.client.post(url, {"title": "Other"}).status_code, 302)
        self.assertEqual(BookSet.objects.get().title, "Sample")
