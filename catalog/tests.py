from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import AccompanyingMaterial, Showcase, Volume


class ISBNLookupViewTest(TestCase):
    @override_settings(STORAGES={
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    })
    @patch("catalog.views.isbn_lookup.perform_isbn_lookup")
    def test_lookup_returns_result(self, mock_lookup):
        self.client.force_login(get_user_model().objects.create_user(username="reader"))
        mock_lookup.return_value = {"result": {"title": "The Silmarillion"}}

        response = self.client.post(reverse("isbn_lookup"), {"isbn": "9780063396197"})

        self.assertContains(response, "The Silmarillion")
        mock_lookup.assert_called_once_with("9780063396197")


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class ShowcaseCreateTest(TestCase):
    def setUp(self):
        self.url = reverse("showcase_create")
        self.staff = get_user_model().objects.create_user(username="curator", is_staff=True)

    def test_creation_requires_staff(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(get_user_model().objects.create_user(username="visitor"))
        self.assertNotContains(self.client.get(reverse("showcase_list")), self.url)
        self.assertEqual(self.client.post(self.url, {"name": "Private"}).status_code, 403)
        self.assertFalse(Showcase.objects.exists())

    def test_create_with_volumes(self):
        self.client.force_login(self.staff)
        volumes = Volume.objects.bulk_create([
            Volume(title=name, sort_title=name, slug=name.lower()) for name in ("Zulu", "Alpha")
        ])
        self.assertContains(self.client.get(reverse("showcase_list")), self.url)
        self.assertContains(self.client.get(self.url), "Alpha")
        response = self.client.post(self.url, {
            "name": "Selections", "description": "Favorites", "volumes": [v.pk for v in volumes],
        })
        showcase = Showcase.objects.get(name="Selections", description="Favorites")
        self.assertRedirects(response, showcase.get_absolute_url())
        self.assertEqual(list(showcase.items.order_by("order", "volume__sort_title").values_list("volume__title", flat=True)),
                         ["Alpha", "Zulu"])

    def test_markdown_description(self):
        self.client.force_login(self.staff)
        editor = self.client.get(self.url)
        self.assertContains(editor, "markdownx-preview")
        self.assertContains(editor, "markdownx-editor")
        self.assertContains(editor, "markdownx/js/markdownx")
        self.assertContains(editor, "data-markdownx-urls-path")
        description = "**Favorites** and *first editions*"
        response = self.client.post(self.url, {"name": "Highlights", "description": description}, follow=True)
        self.assertEqual(Showcase.objects.get().description, description)
        self.assertContains(response, "<strong>Favorites</strong> and <em>first editions</em>")

    def test_validation_and_empty_showcase(self):
        self.client.force_login(self.staff)
        for data in ({"name": " "}, {"name": "Invalid", "volumes": ["999999"]}):
            response = self.client.post(self.url, data)
            self.assertTrue(response.context["form"].errors)
            self.assertFalse(Showcase.objects.exists())
        self.client.post(self.url, {"name": "Coming soon"})
        self.assertFalse(Showcase.objects.get(name="Coming soon").items.exists())

    def test_update_retains_commentary_and_appends_new_volumes(self):
        self.client.force_login(self.staff)
        showcase = Showcase.objects.create(name="Original", description="**First**")
        keep, remove, add = Volume.objects.bulk_create([
            Volume(title=name, slug=name.lower()) for name in ("Keep", "Remove", "Add")
        ])
        item = showcase.items.create(volume=keep, order=7, commentary="Rare edition")
        showcase.items.create(volume=remove, order=9)
        url = reverse("showcase_update", args=[showcase.pk])
        self.assertContains(self.client.get(showcase.get_absolute_url()), url)
        editor = self.client.get(url)
        self.assertContains(editor, "checked", count=2)
        self.assertContains(editor, "markdownx-preview")
        response = self.client.post(url, {
            "name": "Revised", "description": "*Second*", "volumes": [keep.pk, add.pk],
        })
        self.assertRedirects(response, showcase.get_absolute_url())
        showcase.refresh_from_db()
        self.assertEqual((showcase.name, showcase.description), ("Revised", "*Second*"))
        item.refresh_from_db()
        self.assertEqual((item.order, item.commentary), (7, "Rare edition"))
        self.assertEqual(showcase.items.get(volume=add).order, 0)
        self.assertFalse(showcase.items.filter(volume=remove).exists())
        self.assertEqual(Volume.objects.count(), 3)

    def test_delete_requires_confirmation_and_preserves_volumes(self):
        self.client.force_login(self.staff)
        showcase = Showcase.objects.create(name="Selections")
        volume = Volume.objects.bulk_create([Volume(title="Keep", slug="keep")])[0]
        showcase.items.create(volume=volume)
        url = reverse("showcase_delete", args=[showcase.pk])
        self.assertContains(self.client.get(showcase.get_absolute_url()), url)
        self.assertContains(self.client.get(url), "Selections")
        self.assertTrue(Showcase.objects.exists())
        self.assertRedirects(self.client.post(url), reverse("showcase_list"))
        self.assertFalse(Showcase.objects.exists())
        self.assertTrue(Volume.objects.filter(pk=volume.pk).exists())

    def test_only_staff_can_edit_or_delete(self):
        showcase = Showcase.objects.create(name="Original")
        self.client.force_login(get_user_model().objects.create_user(username="reader"))
        detail = self.client.get(showcase.get_absolute_url())
        for route in ("showcase_update", "showcase_delete"):
            url = reverse(route, args=[showcase.pk])
            self.assertNotContains(detail, url)
            self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.client.post(url, {"name": "Changed"}).status_code, 403)
        self.assertEqual(Showcase.objects.get().name, "Original")

    def test_preview_and_save_order_and_markdown(self):
        self.client.force_login(self.staff)
        books = Volume.objects.bulk_create([
            Volume(title=name, sort_title=name.lower(), slug=name.lower())
            for name in ("Zulu", "Delta", "Alpha", "Bravo", "Echo")
        ])
        data = {
            "name": "Display", "volumes": [v.pk for v in books],
            f"volume-{books[0].pk}-order": "1",
            f"volume-{books[0].pk}-commentary": "**Opening** volume",
            f"volume-{books[1].pk}-order": "2",
            f"volume-{books[3].pk}-order": "2",
        }
        expected = ["Zulu", "Bravo", "Delta", "Alpha", "Echo"]
        preview = self.client.post(self.url, dict(data, preview="1"))
        self.assertFalse(Showcase.objects.exists())
        self.assertEqual([f.instance.volume.title for f in preview.context["item_forms"]], expected)
        self.assertContains(preview, "**Opening** volume")
        detail = self.client.post(self.url, data, follow=True)
        self.assertEqual([i.volume.title for i in detail.context["ordered_items"]], expected)
        self.assertContains(detail, "<strong>Opening</strong> volume")
        gallery = self.client.get(reverse("showcase_list"))
        previews = gallery.context["showcase_list"][0].preview_items
        self.assertEqual([i.volume.title for i in previews], expected[:3])

    def test_edit_and_clear_item_fields(self):
        self.client.force_login(self.staff)
        showcase = Showcase.objects.create(name="Selections")
        book = Volume.objects.bulk_create([Volume(title="Book", slug="book")])[0]
        item = showcase.items.create(volume=book, order=5, commentary="Original")
        url = reverse("showcase_update", args=[showcase.pk])
        self.assertContains(self.client.get(url), "Original")
        order = f"item-{item.pk}-order"
        note = f"item-{item.pk}-commentary"
        data = {"name": "Updated", "volumes": [book.pk], order: "-1", note: "*Revised*"}
        invalid = self.client.post(url, data)
        self.assertTrue(invalid.context["item_forms"][0].errors)
        self.assertContains(invalid, "*Revised*")
        item.refresh_from_db()
        showcase.refresh_from_db()
        self.assertEqual((showcase.name, item.order, item.commentary), ("Selections", 5, "Original"))
        data[order] = "3"
        self.assertRedirects(self.client.post(url, data), showcase.get_absolute_url())
        item.refresh_from_db()
        self.assertEqual((item.order, item.commentary), (3, "*Revised*"))
        data[order] = data[note] = ""
        self.assertRedirects(self.client.post(url, data), showcase.get_absolute_url())
        item.refresh_from_db()
        self.assertEqual(item.order, 0)
        self.assertFalse(item.commentary)


@override_settings(STORAGES={
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class MaterialSearchTest(TestCase):
    def test_material_matches(self):
        volume = Volume.objects.create(title="Collected Poems")
        material = AccompanyingMaterial.objects.create(
            volume=volume, material_type="errata", origin="unknown",
            description="Handwritten corrections",
        )
        for query in ("RATa", "slip", " WRITTEN "):
            with self.subTest(query=query):
                response = self.client.get(reverse("search_results"), {"q": query})
                self.assertEqual(response.context["total"], 1)
                self.assertContains(response, 'href="#accompanying-material"')
                self.assertContains(response, material.get_absolute_url())
                self.assertContains(response, "Errata Slip")
                self.assertContains(response, volume.title)
                self.assertContains(response, material.description)

        for query in ("unknown", "   "):
            with self.subTest(query=query):
                response = self.client.get(reverse("search_results"), {"q": query})
                self.assertEqual(response.context["total"], 0)
                self.assertNotContains(response, 'id="accompanying-material"')
