from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import Bibliography, Volume


@override_settings(STORAGES={
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class VolumeReferenceTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user(username="collector"))
        self.source = Bibliography.objects.create(code="ABC", title="A book catalogue")
        self.data = {
            "title": "Atlas", "volume_credits-TOTAL_FORMS": 0, "volume_credits-INITIAL_FORMS": 0,
            "references-TOTAL_FORMS": 2, "references-INITIAL_FORMS": 0,
            "references-0-bibliography": self.source.pk, "references-0-reference_detail": "Page 12",
            "references-1-bibliography": self.source.pk, "references-1-reference_detail": "Plate IV",
        }

    @patch("catalog.views.volumes.cache_google_cover_for_volume")
    def test_create_edit_and_remove(self, cache):
        page = self.client.get(reverse("manual_volume_form"))
        self.assertContains(page, 'name="references-__prefix__-bibliography"')
        self.assertContains(page, "ABC - A book catalogue")
        self.data.update({"materials-TOTAL_FORMS": 1, "materials-INITIAL_FORMS": 0,
                          "materials-0-material_type": "map", "materials-0-origin": "unknown"})
        response = self.client.post(reverse("volume_create"), self.data, headers={"HX-Request": "true"})
        volume = Volume.objects.get()
        self.assertEqual(response["HX-Redirect"], volume.get_absolute_url())
        first, second = volume.bibliography_refs.order_by("pk")
        edit = reverse("volume_update", args=[volume.pk])
        self.assertContains(self.client.get(edit), "Plate IV")
        self.data.update({"references-INITIAL_FORMS": 2, "references-0-id": first.pk,
                          "references-1-id": second.pk, "references-0-DELETE": "on",
                          "references-1-reference_detail": "Plate VI", "materials-TOTAL_FORMS": 0})
        self.assertRedirects(self.client.post(edit, self.data), volume.get_absolute_url())
        ref = volume.bibliography_refs.get()
        self.assertEqual(ref.pk, second.pk)
        self.assertEqual(ref.reference_detail, "Plate VI")
        self.assertEqual(volume.accompanying_materials.count(), 1)
        self.assertContains(self.client.get(volume.get_absolute_url()), "Plate VI")

    def test_missing_source_prevents_partial_save(self):
        del self.data["references-1-bibliography"]
        response = self.client.post(reverse("volume_create"), self.data, headers={"X-Volume-Entry": "1"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("references-1-bibliography", response.json()["errors"])
        self.assertFalse(Volume.objects.exists())

    def test_reference_must_belong_to_volume(self):
        volume = Volume.objects.create(title="Atlas")
        other = Volume.objects.create(title="Other")
        ref = other.bibliography_refs.create(bibliography=self.source, reference_detail="Page 5")
        self.data.update({"references-INITIAL_FORMS": 1, "references-0-id": ref.pk})
        response = self.client.post(reverse("volume_update", args=[volume.pk]), self.data)
        self.assertContains(response, 'id="references" open')
        ref.refresh_from_db()
        self.assertEqual(ref.reference_detail, "Page 5")
        self.assertFalse(volume.bibliography_refs.exists())
