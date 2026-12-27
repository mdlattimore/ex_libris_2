from collections import defaultdict

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from catalog.models import Author, Contributor, Work, WorkContribution


FIELDS = (
    "full_name", "first_name", "middle_name", "last_name", "dob", "dod",
    "nationality", "author_image_url", "bio", "sort_name", "match_name", "slug",
)
KEYS = ("full_name", "match_name", "slug")
EMPTY = (None, "")


class Command(BaseCommand):
    help = "Copy legacy authors, fill missing profile details and add missing work authorship credits."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Plan without writing.")

    @transaction.atomic
    def handle(self, *args, **options):
        dry = options["dry_run"]
        index = {}
        for person in Contributor.objects.all():
            for key in KEYS:
                value = getattr(person, key)
                if value not in EMPTY:
                    index[key, value] = person

        people = {}
        new = []
        fills = []
        conflicts = []
        for author in Author.objects.order_by("pk"):
            data = {key: getattr(author, key) for key in FIELDS}
            matches = {index[key, data[key]] for key in KEYS if (key, data[key]) in index}
            person = index.get(("full_name", author.full_name))
            if matches and matches != {person}:
                conflicts.append(f"Author {author.pk}: ambiguous name, slug or match name")
                continue
            if person is None:
                person = Contributor(**data)
                new.append(person)
            else:
                changes = {}
                for key, value in data.items():
                    current = getattr(person, key)
                    if value in EMPTY or current == value:
                        continue
                    if current in EMPTY:
                        changes[key] = value
                    elif key != "slug":
                        conflicts.append(f"Author {author.pk}, contributor {person.pk}: different {key}")
                    else:
                        self.stdout.write(f"Keeping contributor {person.pk} slug {current}")
                if changes:
                    fills.append((person, changes))
            people[author.pk] = person
            if options["verbosity"] > 1:
                self.stdout.write(f"{author.pk} {author.full_name}: {person.pk or 'new'}")

        if conflicts:
            raise CommandError("\n".join(conflicts))

        role = WorkContribution.Role.AUTHOR
        existing = set()
        positions = defaultdict(int)
        for work_id, person_id, position in WorkContribution.objects.filter(
            role=role
        ).values_list("work_id", "contributor_id", "position"):
            existing.add((work_id, person_id))
            positions[work_id] = max(positions[work_id], position)

        # Once the byline is curated in the contributor form, do not restore
        # a deliberately removed legacy author on a later import.
        works = list(Work.objects.filter(author__isnull=False).exclude(
            contributions__role=role
        ).values_list("pk", "author_id"))
        missing = [(work_id, people[author_id]) for work_id, author_id in works
                   if (work_id, people[author_id].pk) not in existing]
        self.stdout.write(
            f"{'Dry run' if dry else 'Plan'}: {len(people)} authors, {len(new)} new contributors, "
            f"{len(fills)} profiles to complete ({sum(len(c) for _, c in fills)} fields), "
            f"{len(works)} works, {len(missing)} new author credits."
        )
        if dry:
            return

        # Bypass save() so stored name components, sorting and slugs survive unchanged.
        Contributor.objects.bulk_create(new)
        for person, changes in fills:
            Contributor.objects.filter(pk=person.pk).update(**changes)
        by_name = dict(Contributor.objects.values_list("full_name", "pk"))
        WorkContribution.objects.bulk_create([
            WorkContribution(work_id=work_id, contributor_id=by_name[person.full_name],
                             role=role, position=positions[work_id] + 1)
            for work_id, person in missing
        ])
        actual = set(WorkContribution.objects.filter(role=role).values_list(
            "work_id", "contributor_id"
        ))
        if any(person.full_name not in by_name for person in people.values()) or any(
            (work_id, by_name[people[author_id].full_name]) not in actual
            for work_id, author_id in works
        ):
            raise CommandError("Verification failed. Rolling back.")
        self.stdout.write(self.style.SUCCESS("Verified legacy profiles and imported author credits."))
