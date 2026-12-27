from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from catalog.models import Author, Contributor, Work, WorkContribution


class AuthorMigrationTests(TestCase):
    def setUp(self):
        self.author = Author.objects.create(full_name="Anne Smith", bio="Original")
        self.work = Work.objects.create(title="Book", author=self.author)
        self.person = Contributor.objects.create(full_name="Anne Smith", slug="keep-me")

    def migrate(self, **kwargs):
        call_command("migrate_authors_to_contributors", stdout=StringIO(), **kwargs)

    def test_preview_and_repeat(self):
        Author.objects.create(full_name="No Works")
        self.migrate(dry_run=True)
        self.person.refresh_from_db()
        self.assertFalse(self.person.bio)
        self.assertEqual(Contributor.objects.count(), 1)
        self.assertFalse(WorkContribution.objects.exists())
        self.migrate()
        self.migrate()
        self.person.refresh_from_db()
        self.assertEqual(self.person.slug, "keep-me")
        self.assertEqual(self.person.bio, "Original")
        self.assertEqual(Contributor.objects.count(), 2)
        credit = WorkContribution.objects.get()
        self.assertEqual((credit.work, credit.contributor, credit.role, credit.position),
                         (self.work, self.person, "author", 1))

    def test_conflict_stops_copy(self):
        self.person.bio = "Different"
        self.person.save()
        with self.assertRaises(CommandError):
            self.migrate()
        self.assertFalse(WorkContribution.objects.exists())
        self.person.refresh_from_db()
        self.assertEqual(self.person.bio, "Different")
