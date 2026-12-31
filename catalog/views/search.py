from catalog.services.bylines import author_matches, volume_bylines, work_credits
from django.db.models import Q, Count
from django.views.generic import TemplateView

from catalog.models import Contributor, Work, Volume, BookSet, AccompanyingMaterial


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
                "accompanying_material": [],
            })
            return context

        # --- AUTHORS ---
        authors = (
            Contributor.objects.filter(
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
                author_matches(q) |
                Q(notes__icontains=q) |
                Q(genre__name__icontains=q) |
                Q(work_type__icontains=q)
            )
            .select_related("author").prefetch_related(work_credits())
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
                | author_matches(q, "volumes__works__")
            )
            .order_by("sort_title")
        )

        # --- VOLUMES ---
        volumes = (
            Volume.objects.filter(
                Q(title__icontains=q) |
                Q(works__title__icontains=q) |
                author_matches(q, "works__") |
                Q(works__genre__name__icontains=q)
            )
            .select_related("cover_image", "primary_work__author")
            .prefetch_related(*volume_bylines())
            .distinct()
            .order_by("sort_title")
        )

        # --- ACCOMPANYING MATERIAL ---
        matching_types = [
            value for value, label in AccompanyingMaterial.MaterialType.choices
            if q.casefold() in label.casefold()
        ]
        accompanying_material = (
            AccompanyingMaterial.objects.filter(
                Q(material_type__icontains=q) |
                Q(material_type__in=matching_types) |
                Q(description__icontains=q)
            )
            .select_related("volume")
            .order_by("volume__sort_title", "pk")
        )

        # All groups are rendered, so reuse their results for the counts.
        context["total"] = sum(map(len, (authors, works, booksets, volumes, accompanying_material)))
        context.update({
            "authors": authors,
            "works": works,
            "booksets": booksets,
            "volumes": volumes,
            "accompanying_material": accompanying_material,
        })
        return context
