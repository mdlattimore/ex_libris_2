from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from requests import Timeout

from catalog.models import Author, Volume, Work


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class VolumeEntryTests(TestCase):
    headers = {"HX-Request": "true", "X-Volume-Entry": "1"}

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user(username="reader"))

    def test_entry_and_manual_forms(self):
        page = self.client.get(reverse("isbn_lookup"))
        self.assertContains(page, 'id="work-dialog"', count=1)
        self.assertContains(page, 'name="work_credits-0-contributor"')
        self.assertContains(page, '?section=work_credits')
        manual = self.client.get(reverse("manual_volume_form"), headers=self.headers)
        self.assertContains(manual, 'id="manual-form"', count=1)
        self.assertContains(manual, 'name="volume_credits-0-contributor"')
        self.assertContains(manual, '?section=volume_credits')
        for field in manual.context["volume_form"].fields:
            self.assertContains(manual, f'name="{field}"', count=1)

    @patch("catalog.views.isbn_lookup.perform_isbn_lookup")
    def test_prefill_with_missing_date_and_identifiers(self, lookup):
        author = Author.objects.create(full_name="Jane Doe")
        work = Work.objects.create(title="Sample", author=author)
        lookup.return_value = {
            "result": {"title": "Sample", "publisher": "Example Press"},
            "work": work, "author": author,
        }
        response = self.client.post(
            reverse("isbn_lookup"), {"isbn": "978-0-06-339619-7"}, headers=self.headers
        )
        lookup.assert_called_once_with("9780063396197")
        form = response.context["volume_form"]
        self.assertEqual(form["works"].value(), [work.pk])
        self.assertEqual(form["isbn13"].value(), "9780063396197")
        self.assertIsNone(form["publication_year"].value())
        self.assertContains(response, 'value="Example Press"')

    @patch("catalog.views.isbn_lookup.perform_isbn_lookup")
    def test_lookup_failures(self, lookup):
        for error in (LookupError(), Timeout()):
            lookup.side_effect = error
            response = self.client.post(
                reverse("isbn_lookup"), {"isbn": "9780063396197"}, headers=self.headers
            )
            self.assertContains(response, 'role="alert"')
            self.assertNotContains(response, 'id="manual-form"')

    def test_validation_returns_errors_without_replacing_form(self):
        for route, field in (("contributor_create", "full_name"), ("work_create", "title"),
                             ("volume_create", "isbn10")):
            response = self.client.post(reverse(route), {"isbn10": "bad"}, headers=self.headers)
            self.assertEqual(response.status_code, 400)
            self.assertIn(field, response.json()["errors"])

    @patch("catalog.views.volumes.cache_google_cover_for_volume")
    def test_nested_creation_and_redirect(self, cache):
        author = self.client.post(
            reverse("contributor_create"), {"full_name": "Jane Doe"}, headers=self.headers
        ).json()
        work = self.client.post(
            reverse("work_create"), {"title": "Sample", "work_credits-TOTAL_FORMS": 1,
             "work_credits-INITIAL_FORMS": 0, "work_credits-0-contributor": author["id"],
             "work_credits-0-role": "author", "work_credits-0-position": 1},
            headers=self.headers,
        ).json()
        response = self.client.post(
            reverse("volume_create"),
            {"title": "Sample edition", "works": [work["id"]], "primary_work": work["id"],
             "isbn13": "978-0-06-339619-7", "volume_json": '{"title":"Sample"}',
             "volume_credits-TOTAL_FORMS": 0, "volume_credits-INITIAL_FORMS": 0},
            headers=self.headers,
        )
        volume = Volume.objects.get()
        self.assertIsNone(volume.works.get().author_id)
        self.assertEqual(volume.works.get().authors[0].contributor_id, author["id"])
        self.assertFalse(Author.objects.exists())
        self.assertEqual(volume.primary_work_id, work["id"])
        self.assertEqual(volume.isbn13, "9780063396197")
        self.assertEqual(volume.volume_json, {"title": "Sample"})
        self.assertEqual(response["HX-Redirect"], volume.get_absolute_url())
        cache.assert_called_once_with(volume)

    def test_update_existing_volume(self):
        author = Author.objects.create(full_name="Jane Doe")
        work = Work.objects.create(title="Story", author=author)
        volume = Volume.objects.create(title="First edition", primary_work=work)
        volume.works.add(work)
        url = reverse("volume_update", args=[volume.pk])
        page = self.client.get(url)
        for name in page.context["form"].fields:
            self.assertContains(page, f'id="id_{name}"', count=1)
        self.assertContains(page, 'value="First edition"')
        self.assertNotContains(page, 'data-open="work-dialog"')
        self.assertEqual(page.context["form"]["works"].value(), [work.pk])

        data = {"title": "Revised edition", "works": [work.pk], "primary_work": work.pk,
                "volume_credits-TOTAL_FORMS": 1, "volume_credits-INITIAL_FORMS": 0,
                "volume_credits-0-position": 1, "volume_credits-0-role": "",
                "volume_credits-0-contributor": ""}
        invalid = self.client.post(url, {**data, "shipping_cost": "invalid"})
        self.assertContains(invalid, "<details open>")
        self.assertContains(invalid, 'value="Revised edition"')
        saved = self.client.post(url, data)
        self.assertRedirects(saved, volume.get_absolute_url(), fetch_redirect_response=False)
        volume.refresh_from_db()
        self.assertEqual(volume.title, "Revised edition")
        self.assertEqual(volume.works.get(), work)
