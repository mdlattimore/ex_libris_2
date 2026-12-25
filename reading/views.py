from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Prefetch
from django.shortcuts import render, get_object_or_404
from django.views.generic import DetailView, ListView, CreateView, UpdateView, \
    DeleteView

from reading.models import ReadingPath, ReadingPathItem


class ReadingPathCreateView(CreateView):
    model = ReadingPath
    context_object_name = 'readingpath'
    template_name = "reading/reading_path_create_update.html"
    fields = ["name", "description", "overview_notes"]

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class ReadingPathUpdateView(UpdateView):
    model = ReadingPath
    context_object_name = 'readingpath'
    template_name = "reading/reading_path_create_update.html"
    fields = "__all__"


def add_progress(path):
    items = path.items.all()
    status = ReadingPathItem.Status
    path.total = len(items)
    path.completed = sum(item.status == status.COMPLETE for item in items)
    path.current = next((item for item in items if item.status == status.READING), None)
    if path.current is None:
        path.current = next((item for item in items if item.status == status.PLANNED), None)


class ReadingPathDetailView(DetailView):
    model = ReadingPath
    context_object_name = "readingpath"
    template_name = "reading/reading_path_detail.html"
    queryset = ReadingPath.objects.select_related("owner").prefetch_related(
        Prefetch("items", queryset=ReadingPathItem.objects.select_related(
            "work__author", "source_volume__cover_image"
        ))
    )

    def get_context_data(self, **kwargs):
        add_progress(self.object)
        return super().get_context_data(**kwargs)


class ReadingPathListView(ListView):
    model = ReadingPath
    context_object_name = "readingpaths"
    template_name = "reading/reading_path_list.html"
    queryset = ReadingPath.objects.order_by("name", "pk").prefetch_related(
        Prefetch("items", queryset=ReadingPathItem.objects.select_related("work").only(
            "reading_path_id", "status", "work__title"
        ))
    )

    def get_context_data(self, **kwargs):
        for path in self.object_list:
            add_progress(path)
        return super().get_context_data(**kwargs)


class ReadingPathItemCreateView(LoginRequiredMixin, CreateView):
    model = ReadingPathItem
    context_object_name = "item"
    template_name = "reading/reading_path_item_create_update.html"
    fields = ["work", "source_volume", "locator", "position", "notes", "status"]

    def dispatch(self, request, *args, **kwargs):
        self.reading_path = get_object_or_404(
            ReadingPath,
            pk=kwargs["readingpath_pk"],
            owner=request.user,   # important: prevents guessing other users' PKs
        )
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        form.instance.reading_path = self.reading_path
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["readingpath"] = self.reading_path
        return ctx

    def get_success_url(self):
        return self.reading_path.get_absolute_url()


# class ReadingListItemUpdateView(UpdateView):
#     model = ReadingListItem
#     context_object_name = 'item'
#     template_name = "reading/reading_path_item_create_update.html"
#     fields = ["volume", "position", "notes", "status"]
class ReadingPathItemUpdateView(UpdateView):
    model = ReadingPathItem
    context_object_name = 'item'
    template_name = "reading/reading_path_item_create_update.html"
    fields = ["work", "source_volume", "locator", "position", "notes", "status"]

    def get_queryset(self):
        # security: only allow editing items on the current user's lists
        return ReadingPathItem.objects.filter(
            reading_path__owner=self.request.user
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["readingpath"] = self.object.reading_path
        return context

    def get_success_url(self):
        return self.object.reading_path.get_absolute_url()

class ReadingPathItemDeleteView(DeleteView):
    model = ReadingPathItem

    def get_success_url(self):
        return self.object.reading_path.get_absolute_url()