from catalog.services.bylines import author_matches, author_sort_key, volume_bylines
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import F, Prefetch, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.generic import ListView, DetailView, UpdateView

from catalog.forms_images import MaterialImageFormSet, MaterialUploadForm
from catalog.services.images import ingest_material_images
from catalog.forms import VolumeEntryForm, VolumeForm
from catalog.services.covers_google import cache_google_cover_for_volume
from catalog.utils.normalization import normalize_sort_title


from catalog.models import (Volume, Work, VolumeImage,
                            VolumeBibliographyReference, WorkContribution,
                            VolumeContribution, AccompanyingMaterial)

# class VolumeListView(ListView):
#     model = Volume
#     context_object_name = "volumes"
#     template_name = "catalog/volume_list.html"
#
#     def get_queryset(self):
#         return (
#             Volume.objects
#             .select_related("book_set")
#             .prefetch_related("works__author")  # key change
#         )


class VolumeListView(ListView):
    model = Volume
    template_name = "catalog/volume_list.html"
    context_object_name = "volumes"
    paginate_by = 36

    def get_show_all(self):
        return "show_all" in self.request.GET

    def get_paginate_by(self, queryset):
        view = self.request.GET.get("view", "grid")
        if self.get_show_all():
            return None
        return 42 if view == "list" else 33

    SORTS = {
        "title": ["sort_title", "title", "id"],
        "author": ["author_key", "sort_title", "id"],  # <-- added
        "date_added": ["date_added", "id"],
        "pub_year": ["publication_year", "sort_title", "id"],
        "publisher": ["publisher", "sort_title", "id"],
        "acq_date": ["acquisition_date", "sort_title", "id"],
        "status": ["status", "sort_title", "id"],
        "value": ["estimated_value", "sort_title", "id"],
        "isbn": ["isbn13", "sort_title", "id"],
    }

    DEFAULT_SORT = "title"
    DEFAULT_DIR = "asc"

    def get_queryset(self):
        qs = (
            super().get_queryset()
            .select_related(
                "primary_work",
                "book_set",
                "cover_image",
                "primary_work__author",  # needed for author sort + display
            )
            .prefetch_related(*volume_bylines())
        )

        self.query = self.request.GET.get("q", "").strip()
        if self.query:
            isbn = self.query.replace("-", "").replace(" ", "")
            match = (
                Q(title__icontains=self.query)
                | Q(publisher__icontains=self.query)
                | author_matches(self.query, "primary_work__")
                | author_matches(self.query, "works__")
            )
            if isbn:
                match |= Q(isbn10__icontains=isbn) | Q(isbn13__icontains=isbn)
            qs = qs.filter(match).distinct()

        self.binding = self.request.GET.get("binding", "")
        if self.binding in dict(Volume.BINDING_CHOICES):
            qs = qs.filter(binding=self.binding)
        else:
            self.binding = ""

        sort = self.request.GET.get("sort", self.DEFAULT_SORT)
        direction = self.request.GET.get("dir", self.DEFAULT_DIR)

        if sort not in self.SORTS:
            sort = self.DEFAULT_SORT
        if direction not in ("asc", "desc"):
            direction = self.DEFAULT_DIR

        if sort == "author":
            qs = qs.annotate(author_key=author_sort_key(volume=True))
        self.sort = sort
        self.direction = direction

        return qs.order_by(*[
            F(field).desc(nulls_last=True) if direction == "desc"
            else F(field).asc(nulls_last=True)
            for field in self.SORTS[sort]
        ])

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(
            query=self.query, binding=self.binding,
            bindings=Volume.BINDING_CHOICES, **kwargs
        )
        ctx["sort"] = getattr(self, "sort", self.DEFAULT_SORT)
        ctx["dir"] = getattr(self, "direction", self.DEFAULT_DIR)
        ctx["show_all"] = self.get_show_all()

        view = self.request.GET.get("view", "grid")
        if view not in ("grid", "list"):
            view = "grid"
        ctx["view"] = view

        return ctx






class VolumeDetailView(DetailView):
    model = Volume
    context_object_name = "volume"
    template_name = "catalog/volume_detail.html"

    def get_queryset(self):
        credits = WorkContribution.with_contributors()
        works_qs = (
            Work.objects
            .select_related("author")
            .prefetch_related("genre", Prefetch("contributions", queryset=credits))
            .order_by("sort_title")
        )

        images_qs = (
            VolumeImage.objects
            .only(
                "id", "volume_id", "kind", "caption", "sort_order",
                "image_thumb", "image_display", "image_detail", "created_at")
            .order_by("sort_order", "created_at")
        )

        refs_qs = VolumeBibliographyReference.objects.select_related("bibliography")

        return (
            Volume.objects
            .select_related(
                "book_set",
                "cover_image",
                "primary_work",
                "primary_work__author",
            )
            .prefetch_related(
                "bookshelves",
                Prefetch("contributions", queryset=VolumeContribution.with_contributors()),
                Prefetch("primary_work__contributions", queryset=credits),
                Prefetch("works", queryset=works_qs),
                Prefetch("images", queryset=images_qs),
                Prefetch("bibliography_refs", queryset=refs_qs),
            )
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        volume = self.object

        # Zero extra DB hits (because works + works.genres are prefetched)
        genres = []
        seen = set()
        for w in volume.works.all():
            for g in w.genre.all():
                if g.name not in seen:
                    seen.add(g.name)
                    genres.append(g.name)
        genres.sort(key=str.casefold)

        context["genres"] = genres

        imgs = list(volume.images.all())  # uses prefetch if you set it up
        cover_id = volume.cover_image_id

        # cover first, preserve relative order of the rest
        if cover_id:
            imgs.sort(key=lambda im: 0 if im.id == cover_id else 1)

        context["ordered_images"] = imgs
        context[
            "cover_slide_index"] = 0 if cover_id else 0  # cover will be 0 when present
        groups = {}
        for credit in volume.contributions.all():
            groups.setdefault(credit.role, []).append(credit.contributor)
        context["contributors_by_role"] = groups
        return context



class VolumeUpdateView(LoginRequiredMixin, UpdateView):
    model = Volume
    context_object_name = "volume"
    form_class = VolumeForm
    template_name = "catalog/volume_update.html"


    # def get_form(self, form_class=None):
    #     form = super().get_form(form_class)
    #     return form

class AccompanyingMaterialDetailView(DetailView):
    model = AccompanyingMaterial
    queryset = AccompanyingMaterial.objects.select_related("volume__cover_image")
    context_object_name = "accompanying_material"
    template_name = "catalog/accompanying_material_detail.html"


    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        images = self.object.images.all()
        context["images"] = images
        if self.request.user.is_authenticated:
            if "upload_form" not in context:
                context["upload_form"] = MaterialUploadForm()
            if "image_forms" not in context:
                context["image_forms"] = MaterialImageFormSet(queryset=images)
        return context

    @method_decorator(login_required)
    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        action = request.POST.get("action")
        if action == "upload":
            form = MaterialUploadForm(request.POST, request.FILES)
            if form.is_valid():
                try:
                    ingest_material_images(self.object, form.cleaned_data["uploads"])
                except (OSError, ValueError):
                    form.add_error("uploads", "Could not process these images. No images were added.")
                else:
                    return redirect(self.object.get_absolute_url() + "#images")
            return self.render_to_response(self.get_context_data(upload_form=form))
        if action == "save":
            forms = MaterialImageFormSet(request.POST, queryset=self.object.images.all())
            if forms.is_valid():
                with transaction.atomic():
                    forms.save()
                return redirect(self.object.get_absolute_url() + "#images")
            return self.render_to_response(self.get_context_data(image_forms=forms))
        return HttpResponse(status=400)


@login_required
def volume_create_view(request):
    form = VolumeEntryForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        volume = form.save()
        cache_google_cover_for_volume(volume)
        if request.headers.get("HX-Request"):
            return HttpResponse(headers={"HX-Redirect": volume.get_absolute_url()})
        return redirect(volume)
    if request.headers.get("X-Volume-Entry"):
        return JsonResponse({"errors": form.entry_errors()}, status=400)
    return render(request, "partials/manual_form.html", {"volume_form": form})


@login_required
def manual_volume_form(request):
    """Render a blank manual entry form for creating a new Volume."""
    form = VolumeEntryForm()
    context = {"volume_form": form}
    return render(request, "partials/manual_form.html", context)


def volume_redirect_by_id(request, pk):
    vol = get_object_or_404(Volume, pk=pk)
    return redirect("volume_detail", slug=vol.slug)
