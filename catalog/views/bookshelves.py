from catalog.services.bylines import volume_bylines
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Case, Count, F, Prefetch, Q, When
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import ListView, DetailView, CreateView, UpdateView
from django.views.generic.list import MultipleObjectMixin

from catalog.models import Bookshelf, Volume


class BookshelfCreateView(LoginRequiredMixin, CreateView):
    model = Bookshelf
    context_object_name = "bookshelf"
    template_name = "catalog/bookshelf_create_update.html"
    fields = "__all__"


class BookshelfUpdateView(LoginRequiredMixin, UpdateView):
    model = Bookshelf
    context_object_name = "bookshelf"
    template_name = "catalog/bookshelf_create_update.html"
    fields = "__all__"


# class CollectionListView(ListView):
#     model = Collection
#     context_object_name = 'collections'
#     template_name = "catalog/bookshelf_list.html"
#
#     def get_queryset(self):
#         return Collection.objects.all().order_by('name')


class BookshelfListView(ListView):
    model = Bookshelf
    context_object_name = "bookshelves"
    template_name = "catalog/bookshelf_list.html"

    def get_queryset(self):
        self.query = self.request.GET.get("q", "").strip()
        shelves = Bookshelf.objects.annotate(volume_count=Count("volumes"))
        if self.query:
            shelves = shelves.filter(
                Q(name__icontains=self.query) | Q(description__icontains=self.query)
            )
        self.by_size = self.request.GET.get("sort") == "size"
        order = ("-volume_count", "name") if self.by_size else ("name",)
        previews = (
            Volume.objects.select_related("cover_image")
            .only("title", "cover_url", "cover_image__image_display")
            .order_by(
                Case(
                    When(cover_image__isnull=False, then=0),
                    When(cover_url__gt="", then=1),
                    default=2,
                ),
                "sort_title", "pk",
            )[:4]
        )
        return shelves.order_by(*order).prefetch_related(
            Prefetch("volumes", queryset=previews, to_attr="preview_volumes")
        )

    def get_context_data(self, **kwargs):
        return super().get_context_data(query=self.query, by_size=self.by_size, **kwargs)


# class CollectionDetailView(DetailView):
#     model = Collection
#     context_object_name = 'collection'
#     template_name = "catalog/bookshelf_detail.html"

class BookshelfDetailView(DetailView, MultipleObjectMixin):
    model = Bookshelf
    context_object_name = "bookshelf"
    template_name = "catalog/bookshelf_detail.html"
    paginate_by = 36
    sort_options = {
        "title": ("sort_title", "pk"),
        "newest": (F("publication_year").desc(nulls_last=True), "sort_title", "pk"),
        "oldest": (F("publication_year").asc(nulls_last=True), "sort_title", "pk"),
        "acquired": (F("acquisition_date").desc(nulls_last=True), "sort_title", "pk"),
    }

    def get_context_data(self, **kwargs):
        sort = self.request.GET.get("sort", "title")
        if sort not in self.sort_options:
            sort = "title"
        volumes = (
            self.object.volumes.select_related("cover_image", "primary_work__author")
            .prefetch_related(*volume_bylines())
            .order_by(*self.sort_options[sort])
        )
        return super().get_context_data(
            object_list=volumes,
            sort=sort,
            list_mode=self.request.GET.get("view") == "list",
            **kwargs,
        )


def bookshelf_redirect_by_id(request, pk):
    bookshelf = get_object_or_404(Bookshelf, pk=pk)
    return redirect("bookshelf_detail", slug=bookshelf.slug)
