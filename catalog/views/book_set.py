from catalog.services.bylines import author_matches, volume_bylines
from django.db.models import F, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import CreateView, DetailView, UpdateView

from catalog.bookset_forms import BookSetForm

from catalog.models import BookSet, Volume
from catalog.views import CatalogBaseView


def set_volumes():
    return (
        Volume.objects.select_related("cover_image", "primary_work__author")
        .prefetch_related(*volume_bylines())
        .order_by(F("volume_number").asc(nulls_last=True), "sort_title", "pk")
    )


class BookSetEditMixin(LoginRequiredMixin):
    model = BookSet
    form_class = BookSetForm
    template_name = "catalog/bookset_create_update.html"
    context_object_name = "bookset"


class BookSetCreateView(BookSetEditMixin, CreateView):
    pass


class BookSetUpdateView(BookSetEditMixin, UpdateView):
    pass


class BookSetListView(CatalogBaseView):
    model = BookSet
    template_name = "catalog/bookset_list.html"

    def get_queryset(self):
        sets = BookSet.objects.select_related("cover_image").prefetch_related(
            Prefetch("volumes", queryset=set_volumes())
        )
        self.query = self.request.GET.get("q", "").strip()
        if self.query:
            sets = sets.filter(
                Q(title__icontains=self.query)
                | Q(publisher__icontains=self.query)
                | Q(volumes__title__icontains=self.query)
                | author_matches(self.query, "volumes__primary_work__")
                | author_matches(self.query, "volumes__works__")
            ).distinct()
        self.boxed = self.request.GET.get("boxed") == "1"
        if self.boxed:
            sets = sets.filter(is_box_set=True)
        return sets.order_by("sort_title", "title", "pk")

    def get_context_data(self, **kwargs):
        return super().get_context_data(query=self.query, boxed=self.boxed, **kwargs)


class BookSetDetailView(DetailView):
    model = BookSet
    context_object_name = "bookset"
    template_name = "catalog/bookset_detail.html"
    queryset = BookSet.objects.select_related("cover_image").prefetch_related(
        Prefetch("volumes", queryset=set_volumes())
    )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        kinds = ["LEFT", "SPINE", "RIGHT", "OTHER"] if self.object.is_box_set else ["OTHER"]
        photos = self.object.images.filter(kind__in=kinds)
        context["photos"] = sorted(photos, key=lambda photo: kinds.index(photo.kind))
        return context


def bookset_redirect_by_id(request, pk):
    bookset = get_object_or_404(BookSet, pk=pk)
    return redirect("bookset_detail", slug=bookset.slug)
