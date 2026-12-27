import json
from string import ascii_uppercase

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import F, Prefetch, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse_lazy
from django.views.generic import DetailView, CreateView, UpdateView
from django.views.generic import ListView

from catalog.forms import ContributorCreateForm
from catalog.models import Contribution, Contributor, Volume


class ContributorListView(ListView):
    model = Contributor
    template_name = "catalog/contributor_list.html"
    context_object_name = "contributors"
    extra_context = {
        "directory_name": "Contributors",
        "directory_route": "contributor_list",
        "person_label": "contributor",
    }
    paginate_by = 20
    default_role = ""

    def get_queryset(self):
        params = self.request.GET
        self.query = params.get("q", "").strip()
        letter = params.get("letter", "").upper()
        self.letter = letter if len(letter) == 1 and letter in ascii_uppercase else ""
        role = params.get("role", self.default_role)
        self.role = role if role in Contribution.Role.values else ""
        people = Contributor.objects.all()
        if self.query:
            people = people.filter(full_name__icontains=self.query)
        if self.letter:
            people = people.filter(sort_name__istartswith=self.letter)
        if self.role:
            people = people.filter(
                Q(workcontribution__role=self.role) | Q(volumecontribution__role=self.role)
            ).distinct()

        volumes = Volume.objects.select_related("cover_image")
        return people.order_by("sort_name", "pk").prefetch_related(
            Prefetch("workcontribution_set__work__volumes", queryset=volumes),
            Prefetch("volumecontribution_set__volume", queryset=volumes),
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(
            alphabet=ascii_uppercase, letter=self.letter, query=self.query,
            role=self.role, role_choices=Contribution.Role.choices, **kwargs
        )
        for person in context["contributors"]:
            works = {}
            volumes = {}
            roles = set()
            for credit in person.workcontribution_set.all():
                roles.add(credit.role)
                works[credit.work_id] = credit.work
            for work in works.values():
                volumes.update((volume.pk, volume) for volume in work.volumes.all())
            for credit in person.volumecontribution_set.all():
                roles.add(credit.role)
                volumes[credit.volume_id] = credit.volume
            person.role_labels = [role.label for role in Contribution.Role if role in roles]
            person.work_count = len(works)
            person.unique_volumes = sorted(
                volumes.values(), key=lambda volume: (volume.sort_title or "", volume.pk)
            )
        context["authors_display"] = context["contributors"]
        return context


class ContributorDetailView(DetailView):
    model = Contributor
    template_name = "catalog/contributor_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # The shared profile template uses "author" for the displayed person.
        context["author"] = self.object
        groups = {role.label: {} for role in Contribution.Role}
        works = {}
        for credit in self.object.workcontribution_set.select_related("work"):
            work = credit.work
            works[work.pk] = work
            groups[credit.get_role_display()]["work", work.pk] = {
                "item": work, "year": work.first_published, "kind": "Work",
            }
        context["works"] = list(works.values())

        direct_roles = {}
        for credit in self.object.volumecontribution_set.select_related("volume").order_by("role"):
            volume = credit.volume
            label = credit.get_role_display()
            roles = direct_roles.setdefault(volume.pk, [])
            if label not in roles:
                roles.append(label)
            groups[label]["volume", volume.pk] = {
                "item": volume, "year": volume.publication_year, "kind": "Edition",
            }

        def chronological(entry):
            year = entry["year"]
            return year is None, year, entry["item"].sort_title or entry["item"].title

        context["contributions_by_role"] = {
            label: sorted(entries.values(), key=chronological)
            for label, entries in groups.items() if entries
        }
        volumes = Volume.objects.filter(
            Q(works__pk__in=list(works)) | Q(pk__in=list(direct_roles))
        ).select_related("cover_image").distinct().order_by("sort_title", "pk")
        for volume in volumes:
            volume.profile_roles = direct_roles.get(volume.pk, [])
        context["volumes"] = volumes
        return context


class ContributorCreateView(LoginRequiredMixin, CreateView):
    model = Contributor
    form_class = ContributorCreateForm
    success_url = reverse_lazy("contributor_list")

    def get_template_names(self):
        if self.request.headers.get("HX-Request"):
            return ["partials/contributor_create_partial.html"]
        return ["catalog/contributor_create_update.html"]

    def form_valid(self, form):
        self.object = form.save()
        if self.request.headers.get("HX-Request"):
            return JsonResponse({
                "id": self.object.id,
                "name": self.object.full_name
            })
        return redirect(self.success_url)

    def form_invalid(self, form):
        if self.request.headers.get("X-Volume-Entry"):
            return JsonResponse({"errors": form.errors}, status=400)
        if self.request.headers.get("HX-Request"):
            html = render_to_string(
                "partials/contributor_create_partial.html",
                {"form": form},
                request=self.request
            )
            return JsonResponse({"html": html}, status=400)
        return super().form_invalid(form)


class ContributorCreateModalView(LoginRequiredMixin, CreateView):
    model = Contributor
    form_class = ContributorCreateForm
    template_name = "partials/contributor_create_partial.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["section"] = self.request.POST.get("section") or self.request.GET.get("section")
        context["directory"] = (
            self.request.POST.get("directory") or self.request.GET.get("directory")
        ) == "1"
        return context

    def form_valid(self, form):
        self.object = form.save()
        if not self.request.headers.get("HX-Request"):
            return redirect(self.object)
        section = self.request.POST.get("section")
        if section in ("work_credits", "volume_credits"):
            event = {"contributorSaved": {
                "section": section, "id": self.object.pk, "name": self.object.full_name,
            }}
            return HttpResponse(headers={"HX-Trigger": json.dumps(event)})
        if self.request.POST.get("directory") == "1":
            return HttpResponse(headers={"HX-Redirect": self.object.get_absolute_url()})
        return render(self.request, "partials/contributor_option.html", {"contributor": self.object})


class ContributorUpdateView(LoginRequiredMixin, UpdateView):
    model = Contributor
    context_object_name = "contributor"
    form_class = ContributorCreateForm
    template_name = "catalog/contributor_create_update.html"
