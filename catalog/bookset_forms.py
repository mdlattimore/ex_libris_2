from django import forms
from django.db import transaction
from django.db.models import F
from django.forms import BaseFormSet, formset_factory

from catalog.forms import normalize_entry_isbn
from catalog.models import BookSet, Volume


class VolumeChoice(forms.ModelChoiceField):
    def label_from_instance(self, volume):
        return " · ".join(str(value) for value in (
            volume.title, volume.publisher, volume.publication_year, volume.edition, f"#{volume.pk}"
        ) if value)


class SetMemberForm(forms.Form):
    original = forms.IntegerField(required=False, widget=forms.HiddenInput)
    volume = VolumeChoice(queryset=Volume.objects.none(), widget=forms.Select(attrs={"class": "form-select"}))
    number = forms.IntegerField(required=False, min_value=1, label="Volume number",
                                widget=forms.NumberInput(attrs={"class": "form-control"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields["volume"]
        if self.initial.get("volume"):
            self.initial["original"] = self.initial["volume"]
            field.queryset = Volume.objects.filter(pk=self.initial["volume"])
            field.disabled = True
            field.empty_label = None
        else:
            field.queryset = Volume.objects.filter(book_set=None).order_by("sort_title", "pk")


class SetMembers(BaseFormSet):
    def clean(self):
        super().clean()
        # Existing rows are positional. Never apply stale edits to a different volume.
        submitted = [row.cleaned_data.get("original") for row in self.initial_forms]
        if submitted != [item["volume"] for item in self.initial]:
            raise forms.ValidationError("The set has changed. Reload the page before editing its volumes.")
        seen = set()
        for row in self.forms:
            data = row.cleaned_data
            volume = data.get("volume")
            if not volume or data.get("DELETE"):
                continue
            if volume.pk in seen:
                row.add_error("volume", "This volume is already in the list.")
            seen.add(volume.pk)


MembershipFormSet = formset_factory(SetMemberForm, formset=SetMembers, extra=1, can_delete=True)


class BookSetForm(forms.ModelForm):
    isbn10 = forms.CharField(max_length=32, required=False, label="ISBN-10")
    isbn13 = forms.CharField(max_length=32, required=False, label="ISBN-13")
    total_volumes = forms.IntegerField(required=False, min_value=1, label="Volumes in complete set")

    class Meta:
        model = BookSet
        fields = (
            "title", "publisher", "publication_year", "isbn10", "isbn13", "illustrator",
            "total_volumes", "is_box_set", "boxset_case_condition", "description",
            "cover_url", "cover_image", "acquisition_date", "acquisition_year", "source",
            "price", "notes",
        )
        labels = {"is_box_set": "Boxed set", "boxset_case_condition": "Case condition",
                  "cover_url": "Cover URL", "cover_image": "Uploaded cover"}
        widgets = {"acquisition_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        members = []
        if self.instance.pk:
            self.fields["cover_image"].queryset = self.instance.images.all()
            members = list(self.instance.volumes.order_by(
                F("volume_number").asc(nulls_last=True), "sort_title", "pk"
            ).values(volume=F("pk"), number=F("volume_number")))
        else:
            self.fields.pop("cover_image")
        self.members = MembershipFormSet(
            self.data if self.is_bound and any(k.startswith("members-") for k in self.data) else None,
            initial=members, prefix="members",
        )

    def clean_isbn10(self):
        value = self.cleaned_data["isbn10"]
        return normalize_entry_isbn(value, 10) if value else None

    def clean_isbn13(self):
        value = self.cleaned_data["isbn13"]
        return normalize_entry_isbn(value, 13) if value else None

    def clean(self):
        data = super().clean()
        if self.members.is_bound and not self.members.is_valid():
            raise forms.ValidationError("Check the volumes in this set.")
        return data

    @transaction.atomic
    def save(self, commit=True):
        return super().save(commit=commit)

    def _save_m2m(self):
        super()._save_m2m()
        if not self.members.is_bound:
            return
        for row in self.members.forms:
            data = row.cleaned_data
            if data.get("DELETE"):
                if row.initial:
                    self.instance.volumes.filter(pk=row.initial["volume"]).update(
                        book_set=None, volume_number=None
                    )
            elif data.get("volume") and row.has_changed():
                Volume.objects.filter(pk=data["volume"].pk, book_set_id=data["volume"].book_set_id).update(
                    book_set=self.instance, volume_number=data["number"]
                )
