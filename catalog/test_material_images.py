from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image

from catalog.models import AccompanyingMaterial, Volume


def upload():
    stream = BytesIO()
    Image.new("RGB", (300, 200), "blue").save(stream, "PNG")
    return SimpleUploadedFile("scan.png", stream.getvalue(), content_type="image/png")


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class MaterialImagesTest(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user(username="editor"))
        self.volume = Volume.objects.create(title="Collected Poems")
        self.material = self.volume.accompanying_materials.create(
            material_type=AccompanyingMaterial.MaterialType.BOOKLET, origin="unknown",
        )
        self.url = self.material.get_absolute_url()

    def test_gallery(self):
        response = self.client.post(self.url, {"action": "upload", "uploads": [upload(), upload()]})
        self.assertRedirects(response, self.url + "#images")
        first, second = self.material.images.all()
        self.assertEqual([first.sort_order, second.sort_order], [1, 2])
        for field in (first.image_thumb, first.image_display, first.image_detail):
            with Image.open(field) as image:
                self.assertEqual(image.format, "WEBP")
        response = self.client.get(self.url)
        self.assertContains(response, first.image_thumb.url)
        self.assertContains(response, 'name="form-0-caption"')
        data = {
            "action": "save", "form-TOTAL_FORMS": 2, "form-INITIAL_FORMS": 2,
            "form-0-id": first.pk, "form-0-caption": "Back", "form-0-sort_order": 3,
            "form-1-id": second.pk, "form-1-caption": "Front", "form-1-sort_order": 1,
        }
        self.assertEqual(self.client.post(self.url, data).status_code, 302)
        self.assertEqual([i.caption for i in self.material.images.all()], ["Front", "Back"])
        data["form-0-DELETE"] = "on"
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(self.url, data)
        self.assertFalse(first.image_detail.storage.exists(first.image_detail.name))
        self.client.logout()
        response = self.client.get(self.url)
        self.assertContains(response, second.image_detail.url)
        self.assertNotContains(response, "Upload images")
        self.assertEqual(self.client.post(self.url, {"action": "upload", "uploads": upload()}).status_code, 302)
        self.assertEqual(self.material.images.count(), 1)
        with self.captureOnCommitCallbacks(execute=True):
            self.material.delete()
        for field in (second.image_thumb, second.image_display, second.image_detail):
            self.assertFalse(field.storage.exists(field.name))

    def test_invalid_batch(self):
        for files in ([], [upload(), SimpleUploadedFile("bad.jpg", b"bad")]):
            response = self.client.post(self.url, {"action": "upload", "uploads": files})
            self.assertIn("uploads", response.context["upload_form"].errors)
            self.assertFalse(self.material.images.exists())

    def test_edits_are_scoped_to_material(self):
        self.client.post(self.url, {"action": "upload", "uploads": upload()})
        image = self.material.images.get()
        other = self.volume.accompanying_materials.create(material_type="map", origin="unknown")
        response = self.client.post(other.get_absolute_url(), {
            "action": "save", "form-TOTAL_FORMS": 1, "form-INITIAL_FORMS": 1,
            "form-0-id": image.pk, "form-0-caption": "Different item", "form-0-sort_order": 2,
        })
        self.assertIn("id", response.context["image_forms"].errors[0])
        image.refresh_from_db()
        self.assertEqual(image.caption, "")
