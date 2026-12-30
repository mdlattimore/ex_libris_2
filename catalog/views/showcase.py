from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db import transaction
from django.db.models import Count, Prefetch
from django.db.models.functions import NullIf
from django.urls import reverse_lazy
from django.views.generic import DetailView, ListView, CreateView, UpdateView, DeleteView

from catalog.forms import ShowcaseForm, ShowcaseItemForm
from catalog.models import Showcase, ShowcaseItem


# Zero is the model default for a volume without an explicit position.
ITEM_ORDER = (NullIf('order', 0).asc(nulls_last=True), 'volume__sort_title', 'volume__title', 'pk')


class ShowcaseListView(ListView):
    model = Showcase
    context_object_name = 'showcase_list'
    template_name = 'catalog/showcase_list.html'
    ordering = ['name']

    def get_queryset(self):
        previews = (
            ShowcaseItem.objects.select_related('volume__cover_image')
            .order_by(*ITEM_ORDER)[:3]
        )
        return (
            super().get_queryset()
            .annotate(volume_count=Count('items'))
            .prefetch_related(Prefetch('items', queryset=previews, to_attr='preview_items'))
        )


class ShowcaseDetailView(DetailView):
    model = Showcase
    template_name = 'catalog/showcase_detail.html'
    context_object_name = 'showcase'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['ordered_items'] = (
            self.object.items
            .select_related('volume')
            .order_by(*ITEM_ORDER)
        )
        return context


class ShowcaseStaffMixin(LoginRequiredMixin, UserPassesTestMixin):
    model = Showcase

    def test_func(self):
        return self.request.user.is_staff


class ShowcaseEditMixin(ShowcaseStaffMixin):
    form_class = ShowcaseForm
    template_name = 'catalog/showcase_create.html'

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        existing = []
        if self.object:
            existing = list(self.object.items.select_related('volume').order_by(*ITEM_ORDER))
        current_ids = {item.volume_id for item in existing}
        form.initial['volumes'] = current_ids
        self.item_forms = []
        self.removed = []
        selected = current_ids
        additions = []
        if form.is_bound:
            if 'preview' in self.request.POST:
                form.fields['name'].required = False
            form.is_valid()
            form.fields['name'].required = True
            if 'volumes' in form.cleaned_data:
                volumes = form.cleaned_data['volumes']
                selected = {volume.pk for volume in volumes}
                additions = [ShowcaseItem(volume=v) for v in volumes if v.pk not in current_ids]

        for item in existing + additions:
            if item.volume_id not in selected:
                self.removed.append(item.pk)
                continue
            prefix = f'item-{item.pk}' if item.pk else f'volume-{item.volume_id}'
            initial = {'order': item.order or None, 'commentary': item.commentary or ''}
            data = None
            if form.is_bound:
                data = {}
                for field, value in initial.items():
                    key = f'{prefix}-{field}'
                    data[key] = form.data.get(key, value)
            self.item_forms.append(ShowcaseItemForm(data, instance=item, prefix=prefix, initial=initial))
        return form

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['item_forms'] = self.item_forms
        context['empty_item'] = ShowcaseItemForm(prefix='volume-__id__', initial={'order': None})
        return context

    @transaction.atomic
    def form_valid(self, form):
        valid = all([editor.is_valid() for editor in self.item_forms])
        if 'preview' in self.request.POST:
            self.item_forms.sort(key=lambda editor: (
                editor.instance.order or float('inf'), editor.instance.volume.sort_title,
                editor.instance.volume.title,
            ))
            return self.render_to_response(self.get_context_data(form=form))
        if not valid:
            return self.form_invalid(form)
        response = super().form_valid(form)
        if self.removed:
            self.object.items.filter(pk__in=self.removed).delete()
        for editor in self.item_forms:
            if not editor.instance.pk or editor.has_changed():
                editor.instance.showcase = self.object
                editor.save()
        return response


class ShowcaseCreateView(ShowcaseEditMixin, CreateView):
    pass


class ShowcaseUpdateView(ShowcaseEditMixin, UpdateView):
    pass


class ShowcaseDeleteView(ShowcaseStaffMixin, DeleteView):
    template_name = 'catalog/showcase_confirm_delete.html'
    success_url = reverse_lazy('showcase_list')
    http_method_names = ['get', 'head', 'post', 'options']
