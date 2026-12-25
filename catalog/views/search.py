from django.db.models import Q, Count, Prefetch
from django.views.generic import TemplateView

from catalog.models import Author, Work, Volume, BookSet


class SearchResultsView(TemplateView):
    template_name = "catalog/search_results.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        q = self.request.GET.get("q", "").strip()
        context["query"] = q
        context["total"] = 0

        if not q:
            context.update({
                "authors": [],
                "works": [],
                "booksets": [],
                "volumes": [],
            })
            return context

        # --- AUTHORS ---
        authors = (
            Author.objects.filter(
                Q(full_name__icontains=q) |
                Q(bio__icontains=q)  # keep if you have this field
            )
            .annotate(name_match=Q(full_name__icontains=q))
            .order_by("-name_match", "sort_name")
        )

        # --- WORKS ---
        # Avoid per-row work.volumes.exists/count by annotating once.
        works = (
            Work.objects.filter(
                Q(title__icontains=q) |
                Q(author__full_name__icontains=q) |
                Q(notes__icontains=q) |
                Q(genre__name__icontains=q) |
                Q(work_type__icontains=q)
            )
            .select_related("author")
            .annotate(volume_count=Count("volumes", distinct=True))
            .distinct()
            .order_by("sort_title")
        )

        # --- BOOKSETS ---
        # Avoid per-row bs.volumes.count by annotating once.
        booksets = (
            BookSet.objects.select_related("cover_image")
            .annotate(volume_count=Count("volumes", distinct=True))
            .filter(
                Q(title__icontains=q)
                | Q(illustrator__icontains=q)  # keep if this exists
                | Q(volumes__title__icontains=q)
                | Q(volumes__works__title__icontains=q)
                | Q(volumes__works__author__full_name__icontains=q)
            )
            .order_by("sort_title")
        )

        # --- VOLUMES ---
        # Prefetch works with author in one go; template should NOT call .first().
        works_qs = Work.objects.select_related("author").order_by("sort_title")

        volumes = (
            Volume.objects.filter(
                Q(title__icontains=q) |
                Q(works__title__icontains=q) |
                Q(works__author__full_name__icontains=q) |
                Q(works__genre__name__icontains=q)
            )
            .select_related("cover_image", "primary_work__author")
            .prefetch_related(Prefetch("works", queryset=works_qs))
            .distinct()
            .order_by("sort_title")
        )

        # All four groups are rendered, so reuse their results for the counts.
        context["total"] = sum(map(len, (authors, works, booksets, volumes)))
        context.update({
            "authors": authors,
            "works": works,
            "booksets": booksets,
            "volumes": volumes,
        })
        return context
