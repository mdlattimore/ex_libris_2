from django.contrib.auth import get_user_model
from django.urls import reverse
import json
from django.test import TestCase, override_settings

from catalog.models import Author, Contributor, Volume, VolumeContribution, Work, WorkContribution
from catalog.views.volumes import VolumeDetailView
from catalog.views.works import WorkDetailView


@override_settings(STORAGES={
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class ContributorDetailTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.legacy = Author.objects.create(full_name="Legacy Writer")
        cls.work = Work.objects.create(title="Two Voices", author=cls.legacy)
        cls.volume = Volume.objects.create(title="Collected Voices")
        cls.volume.works.add(cls.work)
        cls.first = Contributor.objects.create(full_name="Zoe Smith")
        cls.second = Contributor.objects.create(full_name="Alice Green")
        VolumeContribution.objects.create(volume=cls.volume, role="editor", contributor=cls.second)

    def add_authors(self):
        for position, person in [(2, self.second), (1, self.first)]:
            WorkContribution.objects.create(work=self.work, contributor=person,
                                            role="author", position=position)

    def test_legacy_fallback(self):
        for obj in [self.work, self.volume]:
            self.assertContains(self.client.get(obj.get_absolute_url()), self.legacy.full_name)

    def test_byline_and_profile(self):
        self.add_authors()
        self.volume.primary_work = self.work
        self.volume.save()
        for obj in [self.work, self.volume]:
            response = self.client.get(obj.get_absolute_url())
            self.assertContains(response, self.first.get_absolute_url())
            self.assertNotContains(response, self.legacy.full_name)
            html = response.content.decode()
            self.assertLess(html.index(self.first.full_name), html.index(self.second.full_name))
        self.assertContains(response, "Editor:")
        profile = self.client.get(self.second.get_absolute_url())
        self.assertContains(profile, self.work.get_absolute_url())
        self.assertContains(profile, self.volume.get_absolute_url())

    def test_prefetched_roles(self):
        self.add_authors()
        work = WorkDetailView.queryset.get(pk=self.work.pk)
        volume = VolumeDetailView().get_queryset().get(pk=self.volume.pk)
        with self.assertNumQueries(0):
            self.assertEqual(work.display_authors, [self.first, self.second])
            self.assertEqual(volume.display_authors, work.display_authors)
            self.assertEqual(volume.editors[0].contributor, self.second)
            self.assertEqual(volume.authors, [])

    def test_profile_uses_author_layout_and_unique_shelf(self):
        self.add_authors()
        for person in (self.first, self.second):
            response = self.client.get(person.get_absolute_url())
            self.assertTemplateUsed(response, "catalog/author_detail.html")
            self.assertContains(response, "Volumes on the shelves")
            self.assertEqual(list(response.context["volumes"]), [self.volume])
            self.assertContains(response, "Author (1)")
            if person == self.second:
                self.assertContains(response, "Editor (1)")
                self.assertContains(response, self.volume.get_absolute_url(), count=2)
            else:
                self.assertNotContains(response, "Editor (1)")
            self.assertContains(response, self.work.get_absolute_url(), count=1)
        self.assertContains(response, "Editor")

    def test_directory_combines_roles_and_filters(self):
        self.add_authors()
        Contributor.objects.filter(pk=self.second.pk).update(dob="1900-01-02", dod="1970-04-05")
        url = reverse("contributor_list")
        response = self.client.get(url, {"role": "editor", "letter": "G", "q": "Alice"})
        self.assertContains(response, "Author, Editor")
        self.assertContains(response, "Born Jan 2, 1900")
        self.assertContains(response, "Died Apr 5, 1970")
        self.assertContains(response, self.volume.get_absolute_url(), count=1)
        self.assertContains(response, self.second.get_absolute_url(), count=1)
        self.assertNotContains(response, self.first.full_name)
        self.assertContains(self.client.get(url, {"role": "author"}), self.first.full_name)
        self.assertContains(self.client.get(url, {"role": "translator"}), "No contributors found.")
        directory = self.client.get(reverse("author_list"))
        self.assertContains(directory, self.first.get_absolute_url())
        self.assertNotContains(directory, self.legacy.full_name)


@override_settings(STORAGES={
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class ContributorFormTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="cataloguer", is_staff=True)
        self.client.force_login(self.user)
        self.create = reverse("contributor_create")
        self.modal = reverse("contributor_create_modal")
        self.headers = {"HX-Request": "true"}

    def test_create_and_update_person_only(self):
        self.assertContains(self.client.get(reverse("contributor_list")), self.create)
        response_create = self.client.get(self.create)
        self.assertEqual(list(response_create.context["form"].fields), [
            "full_name", "dob", "dod", "nationality", "author_image_url", "bio",
        ])
        response = self.client.post(self.create, {"full_name": "Jane Smith", "bio": "Writer"})
        self.assertRedirects(response, reverse("contributor_list"))
        person = Contributor.objects.get()
        profile = person.get_absolute_url()
        edit = reverse("contributor_update", args=[person.pk])
        self.assertContains(self.client.get(profile), edit)
        edit_page = self.client.get(edit)
        self.assertContains(edit_page, "Writer")
        for page, back, action in [(response_create, reverse("contributor_list"), "Save contributor"),
                                   (edit_page, profile, "Save changes")]:
            self.assertContains(page, 'class="entry-form"')
            self.assertContains(page, 'class="entry-actions"')
            self.assertContains(page, f'href="{back}">Cancel')
            self.assertContains(page, action)
        response = self.client.post(edit, {"full_name": "Jane Brown", "dob": "1970-02-03"})
        self.assertRedirects(response, profile)
        person.refresh_from_db()
        self.assertEqual(person.full_name, "Jane Brown")
        self.assertEqual(str(person.dob), "1970-02-03")
        self.assertFalse(Author.objects.exists())
        self.assertFalse(WorkContribution.objects.exists())
        self.assertFalse(VolumeContribution.objects.exists())

    def test_modal_errors_and_saves(self):
        response = self.client.get(self.modal, {"directory": "1"}, headers=self.headers)
        self.assertContains(response, 'id="contributor-dialog"')
        response = self.client.post(self.modal, {"directory": "1"}, headers=self.headers)
        self.assertContains(response, "This field is required")
        self.assertContains(response, 'name="directory"')
        response = self.client.post(self.modal, {"full_name": "Jane Brown", "directory": "1"},
                                    headers=self.headers)
        self.assertEqual(response["HX-Redirect"], Contributor.objects.get().get_absolute_url())
        response = self.client.post(self.modal, {"full_name": "Amy Jones"}, headers=self.headers)
        self.assertContains(response, "beforeend:#id_contributor")
        self.assertContains(response, "Amy Jones")
        response = self.client.post(self.create, {"full_name": "Joan Brown"})
        self.assertContains(response, "already exists")
        self.assertEqual(Contributor.objects.count(), 2)

    def test_inline_json(self):
        response = self.client.post(self.create, {}, headers=self.headers)
        self.assertEqual(response.status_code, 400)
        self.assertIn("contributor-dialog", response.json()["html"])
        response = self.client.post(self.create, {"full_name": "Mary Green"}, headers=self.headers)
        self.assertEqual(response.json(), {"id": Contributor.objects.get().pk, "name": "Mary Green"})

    def test_anonymous_writes_redirect_to_login(self):
        self.client.logout()
        for url in (self.create, self.modal, reverse("contributor_update", args=[1])):
            self.assertEqual(self.client.post(url, {"full_name": "Jane Doe"}).status_code, 302)
        self.assertFalse(Contributor.objects.exists())

    def test_work_authors_across_catalog(self):
        first = Contributor.objects.create(full_name="Zoe Smith")
        second = Contributor.objects.create(full_name="Jane Brown")
        editor = Contributor.objects.create(full_name="Ann Green")
        url = reverse("work_create")
        for path in [url, reverse("work_create_modal")]:
            page = self.client.get(path)
            self.assertContains(page, 'name="work_credits-0-contributor"')
            self.assertNotContains(page, 'id="id_author"')
            self.assertContains(page, self.modal)
        response = self.client.post(url, {
            "title": "Shared", "work_credits-TOTAL_FORMS": 2, "work_credits-INITIAL_FORMS": 0,
            "work_credits-0-contributor": first.pk, "work_credits-0-role": "author",
            "work_credits-0-position": 1, "work_credits-1-contributor": second.pk,
            "work_credits-1-role": "author", "work_credits-1-position": 2,
        })
        self.assertRedirects(response, reverse("work_list"))
        work = Work.objects.get()
        self.assertEqual(work.display_authors, [first, second])
        credit = WorkContribution.objects.create(work=work, contributor=editor, role="editor")
        volume = Volume.objects.create(title="Edition")
        volume.works.add(work)
        for route in ("work_list", "volume_list", "search_results"):
            page = self.client.get(reverse(route), {"q": "Brown", "sort": "author"})
            self.assertContains(page, "Zoe Smith")
            self.assertContains(page, "Jane Brown")
            self.assertNotContains(page, "Ann Green")
        self.assertContains(self.client.get(reverse("stats")), "Jane Brown")
        edit = reverse("work_update", args=[work.pk])
        self.assertContains(self.client.get(edit), f'value="{first.pk}" selected')
        data = {"title": "Shared", "work_credits-TOTAL_FORMS": 3, "work_credits-INITIAL_FORMS": 3}
        for index, row in enumerate(work.contributions.order_by("pk")):
            prefix = f"work_credits-{index}-"
            data.update({prefix + "id": row.pk, prefix + "contributor": row.contributor_id,
                         prefix + "role": row.role, prefix + "position": row.position})
        data["work_credits-0-DELETE"] = "on"
        self.assertRedirects(self.client.post(edit, data), work.get_absolute_url())
        work.refresh_from_db()
        self.assertEqual(work.display_authors, [second])
        self.assertEqual(work.editors, [credit])

    def test_volume_credit_lifecycle(self):
        headers = {"HX-Request": "true", "X-Volume-Entry": "1"}
        person = Contributor.objects.create(full_name="Joan Green")
        data = {
            "title": "Translation", "volume_credits-TOTAL_FORMS": 2, "volume_credits-INITIAL_FORMS": 0,
            "volume_credits-0-contributor": person.pk, "volume_credits-0-role": "translator",
            "volume_credits-0-position": 2, "volume_credits-1-contributor": person.pk,
            "volume_credits-1-role": "translator", "volume_credits-1-position": 1,
        }
        create = reverse("volume_create")
        invalid = self.client.post(create, data, headers=headers)
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("volume_credits-1-contributor", invalid.json()["errors"])
        self.assertFalse(Volume.objects.exists())
        data["volume_credits-1-role"] = "editor"
        result = self.client.post(create, data, headers=headers)
        self.assertEqual(result.status_code, 200)
        volume = Volume.objects.get()
        self.assertEqual(volume.editors[0].contributor, person)
        self.assertEqual(volume.translators[0].position, 2)
        edit = reverse("volume_update", args=[volume.pk])
        self.assertContains(self.client.get(edit), "Volume contributors")
        data.update({
            "volume_credits-INITIAL_FORMS": 2, "volume_credits-0-id": volume.translators[0].pk,
            "volume_credits-1-id": volume.editors[0].pk, "volume_credits-1-DELETE": "on",
            "volume_credits-0-role": "illustrator", "volume_credits-0-position": 0,
            "title": "Changed",
        })
        self.assertContains(self.client.post(edit, data), "Position must be at least 1.")
        volume.refresh_from_db()
        self.assertEqual(volume.title, "Translation")
        self.assertEqual(volume.contributions.count(), 2)
        data["volume_credits-0-position"] = 3
        self.assertRedirects(self.client.post(edit, data), volume.get_absolute_url())
        self.assertEqual(volume.illustrators[0].position, 3)
        self.assertEqual(volume.contributions.count(), 1)
        self.assertTrue(Contributor.objects.filter(pk=person.pk).exists())

    def test_contributor_dialog_targets_requested_formset(self):
        for section in ("work_credits", "volume_credits"):
            response = self.client.post(self.modal, {"section": section}, headers=self.headers)
            self.assertContains(response, f'name="section" value="{section}"')
            name = "Anne Grey" if section == "work_credits" else "Bob White"
            response = self.client.post(self.modal, {"section": section, "full_name": name},
                                        headers=self.headers)
            event = json.loads(response["HX-Trigger"])["contributorSaved"]
            self.assertEqual(event["section"], section)
            self.assertEqual(event["id"], Contributor.objects.get(full_name=name).pk)

    def test_removing_last_migrated_credit_does_not_restore_legacy_byline(self):
        legacy = Author.objects.create(full_name="Jane Doe")
        person = Contributor.objects.create(full_name=legacy.full_name)
        work = Work.objects.create(title="Sample", author=legacy)
        row = work.contributions.create(contributor=person, role="author")
        response = self.client.post(reverse("work_update", args=[work.pk]), {
            "title": work.title, "work_credits-TOTAL_FORMS": 1, "work_credits-INITIAL_FORMS": 1,
            "work_credits-0-id": row.pk, "work_credits-0-DELETE": "on",
        })
        self.assertRedirects(response, work.get_absolute_url())
        work.refresh_from_db()
        self.assertEqual(work.display_authors, [])
        self.assertTrue(Author.objects.filter(pk=legacy.pk).exists())
        self.assertTrue(Contributor.objects.filter(pk=person.pk).exists())
