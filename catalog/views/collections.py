from catalog.services.bylines import author_sort_key, work_credits
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, F, Prefetch, Q
from django.views.generic import ListView, DetailView, CreateView, UpdateView

from catalog.models import Collection, Volume, Work


class CollectionCreateView(LoginRequiredMixin, CreateView):
    model = Collection
    context_object_name = "collection"
    template_name = "catalog/collection_create_update.html"
    fields = "__all__"


class CollectionUpdateView(LoginRequiredMixin, UpdateView):
    model = Collection
    context_object_name = "collection"
    template_name = "catalog/collection_create_update.html"
    fields = "__all__"


class CollectionListView(ListView):
    model = Collection
    context_object_name = "collections"
    template_name = "catalog/collection_list.html"

    def get_queryset(self):
        self.query = self.request.GET.get("q", "").strip()
        self.by_size = self.request.GET.get("sort") == "size"
        collections = Collection.objects.all()
        if self.query:
            collections = collections.filter(
                Q(name__icontains=self.query) | Q(description__icontains=self.query)
            )
        previews = Work.objects.select_related("author").prefetch_related(work_credits()).order_by("sort_title", "pk")[:3]
        order = ("-work_count", "name") if self.by_size else ("name",)
        return (
            collections.annotate(
                work_count=Count("works", distinct=True),
                author_count=Count("works__contributions__contributor", distinct=True,
                                   filter=Q(works__contributions__role="author"))
            )
            .prefetch_related(Prefetch("works", queryset=previews, to_attr="preview"))
            .order_by(*order)
        )

    def get_context_data(self, **kwargs):
        return super().get_context_data(query=self.query, by_size=self.by_size, **kwargs)


class CollectionDetailView(DetailView):
    model = Collection
    context_object_name = "collection"
    template_name = "catalog/collection_detail.html"

    def get_context_data(self, **kwargs):
        ordering = {
            "title": (),
            "author": (author_sort_key(),),
            "year": (F("first_published").asc(nulls_last=True),),
        }
        sort = self.request.GET.get("sort", "title")
        if sort not in ordering:
            sort = "title"
        volumes = Volume.objects.select_related("cover_image").order_by(
            F("publication_year").asc(nulls_last=True), "sort_title", "pk"
        )
        works = (
            self.object.works.select_related("author").prefetch_related(work_credits())
            .prefetch_related(Prefetch("volumes", queryset=volumes))
            .order_by(*ordering[sort], "sort_title", "pk")
        )
        return super().get_context_data(
            works=works, sort=sort, author_count=len({c.contributor_id for work in works for c in work.authors}),
            **kwargs,
        )
