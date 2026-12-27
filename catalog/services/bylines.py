"""Shared queries for work authors, including coauthors."""

from django.db.models import OuterRef, Prefetch, Q, Subquery
from django.db.models.functions import Coalesce

from catalog.models import Work, WorkContribution


def work_credits(path="contributions"):
    return Prefetch(path, queryset=WorkContribution.with_contributors())


def volume_bylines():
    return (
        work_credits("primary_work__contributions"),
        Prefetch("works", queryset=Work.objects.select_related("author").prefetch_related(work_credits())),
    )


def author_matches(query, prefix=""):
    return Q(**{
        prefix + "contributions__role": WorkContribution.Role.AUTHOR,
        prefix + "contributions__contributor__full_name__icontains": query,
    })


def author_sort_key(volume=False):
    work_id = OuterRef("pk")
    if volume:
        first_work = Work.objects.filter(volumes=OuterRef(OuterRef("pk"))).order_by("sort_title", "pk")
        work_id = Coalesce(OuterRef("primary_work_id"), Subquery(first_work.values("pk")[:1]))
    credits = WorkContribution.objects.filter(
        work_id=work_id, role=WorkContribution.Role.AUTHOR
    ).order_by("position", "pk")
    return Subquery(credits.values("contributor__sort_name")[:1])
