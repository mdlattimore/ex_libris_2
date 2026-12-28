from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.test import TestCase, override_settings

from catalog.models import AccompanyingMaterial, Volume


@override_settings(STORAGES={
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class AccompanyingMaterialTests(TestCase):
    def test_minimal_record(self):
        volume = Volume.objects.create(title="Collected Letters")
        item = AccompanyingMaterial.objects.create(volume=volume, material_type="letter", origin="unknown")
        page = self.client.get(item.get_absolute_url())
        self.assertContains(page, "<h1>Letter</h1>")
        self.assertContains(page, volume.get_absolute_url())
        self.assertContains(page, "Unknown")
        self.assertNotContains(page, "<h2>Description</h2>")
        self.assertNotContains(page, "Current location")
        self.assertNotContains(page, "None")

    def test_complete_record(self):
        volume = Volume.objects.create(title="Atlas", cover_url="https://example.org/atlas.jpg")
        item = AccompanyingMaterial.objects.create(
            volume=volume, material_type="map", origin="publisher_issued",
            description="Foldout map", date="c. 1920", original_location="Back pocket",
            current_location="Map folder", condition="Creased", notes="Ink & pencil",
        )
        page = self.client.get(item.get_absolute_url())
        for text in ("Publisher-issued", "Foldout map", "c. 1920", "Back pocket", "Map folder",
                     "Creased", "Ink &amp; pencil", volume.cover_url):
            self.assertContains(page, text)


@override_settings(STORAGES={
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class MaterialEntryTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user(username="collector"))
        self.headers = {"HX-Request": "true", "X-Volume-Entry": "1"}
        self.data = {
            "title": "Atlas", "volume_credits-TOTAL_FORMS": 0, "volume_credits-INITIAL_FORMS": 0,
            "materials-TOTAL_FORMS": 2, "materials-INITIAL_FORMS": 0,
            "materials-0-material_type": "map", "materials-0-origin": "publisher_issued",
            "materials-0-description": "First map", "materials-0-date": "c. 1920",
            "materials-0-original_location": "Back pocket", "materials-0-current_location": "Folder",
            "materials-0-condition": "Creased", "materials-0-notes": "Fragile",
            "materials-1-material_type": "map", "materials-1-origin": "subsequently_added",
            "materials-1-description": "Second map",
        }

    @patch("catalog.views.volumes.cache_google_cover_for_volume")
    def test_create_edit_remove(self, cache):
        form = self.client.get(reverse("manual_volume_form"), headers=self.headers)
        self.assertContains(form, 'name="materials-__prefix__-material_type"')
        self.assertContains(form, 'name="materials-TOTAL_FORMS"')
        response = self.client.post(reverse("volume_create"), self.data, headers=self.headers)
        volume = Volume.objects.get()
        self.assertEqual(response["HX-Redirect"], volume.get_absolute_url())
        first, second = volume.accompanying_materials.order_by("pk")
        self.assertEqual(first.current_location, "Folder")
        self.assertEqual(first.notes, "Fragile")
        self.assertContains(self.client.get(volume.get_absolute_url()), second.get_absolute_url())
        edit = reverse("volume_update", args=[volume.pk])
        shortcut = f"{edit}?material={second.pk}#material-{second.pk}"
        self.assertContains(self.client.get(second.get_absolute_url()), shortcut)
        page = self.client.get(shortcut)
        self.assertContains(page, f'id="material-{second.pk}" open')
        self.assertNotContains(page, f'id="material-{first.pk}" open')
        self.data.update({"materials-INITIAL_FORMS": 2, "materials-0-id": first.pk,
                          "materials-1-id": second.pk, "materials-0-DELETE": "on",
                          "materials-1-description": "Updated map", "materials-1-origin": ""})
        invalid = self.client.post(edit, self.data)
        self.assertContains(invalid, "Updated map")
        self.assertContains(invalid, f'id="material-{second.pk}" open')
        self.assertEqual(volume.accompanying_materials.count(), 2)
        self.data["materials-1-origin"] = "unknown"
        self.assertRedirects(self.client.post(edit, self.data), volume.get_absolute_url())
        saved = volume.accompanying_materials.get()
        self.assertEqual(saved.pk, second.pk)
        self.assertEqual(saved.description, "Updated map")

    def test_invalid_material_prevents_partial_create(self):
        self.data.pop("materials-1-origin")
        response = self.client.post(reverse("volume_create"), self.data, headers=self.headers)
        self.assertEqual(response.status_code, 400)
        self.assertIn("materials-1-origin", response.json()["errors"])
        self.assertFalse(Volume.objects.exists())
        self.assertFalse(AccompanyingMaterial.objects.exists())

    def test_unrelated_volume_cannot_claim_another_material(self):
        volume = Volume.objects.create(title="Atlas")
        other = Volume.objects.create(title="Other")
        letter = other.accompanying_materials.create(material_type="letter", origin="unknown")
        self.data.update({"materials-INITIAL_FORMS": 1, "materials-0-id": letter.pk})
        response = self.client.post(reverse("volume_update", args=[volume.pk]), self.data)
        self.assertContains(response, "Check the accompanying materials")
        self.assertFalse(volume.accompanying_materials.exists())
        letter.refresh_from_db()
        self.assertEqual(letter.volume, other)
