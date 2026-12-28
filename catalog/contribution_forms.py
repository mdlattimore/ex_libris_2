from django import forms
from django.db import transaction
from django.forms import BaseInlineFormSet, inlineformset_factory

from .models import Volume, VolumeContribution, Work, WorkContribution


class CreditRows(BaseInlineFormSet):
    def get_form_kwargs(self, index):
        kwargs = super().get_form_kwargs(index)
        if self.model is WorkContribution and (index is None or index >= self.initial_form_count()):
            kwargs["initial"] = {"role": WorkContribution.Role.AUTHOR}
        return kwargs

    def clean(self):
        super().clean()
        seen = set()
        for row in self.forms:
            data = row.cleaned_data
            if data.get("DELETE"):
                continue
            if data.get("position") == 0:
                row.add_error("position", "Position must be at least 1.")
            if not data.get("contributor") or not data.get("role"):
                continue
            key = data["contributor"].pk, data["role"]
            if key in seen:
                row.add_error("contributor", "This person already has this role.")
            seen.add(key)


def credit_rows(parent, credit):
    return inlineformset_factory(
        parent, credit, formset=CreditRows, fields=("contributor", "role", "position"),
        extra=1, can_delete=True,
        widgets={"position": forms.NumberInput(attrs={"min": 1})},
    )


class WithCredits:
    """Validate the inline rows with the parent and save both in one transaction."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.credits = self.credit_formset(
            data=self.data if self.is_bound else None,
            instance=self.instance, prefix=f"{self.instance._meta.model_name}_credits",
        )

        self.inline_groups = {"contribution rows": self.credits}

    def clean(self):
        data = super().clean()
        errors = [
            f"Check the {label} before saving."
            for label, group in self.inline_groups.items() if not group.is_valid()
        ]
        if errors:
            raise forms.ValidationError(errors)
        return data

    def entry_errors(self):
        errors = dict(self.errors)
        for group in self.inline_groups.values():
            for row in group.forms:
                if not row.cleaned_data.get("DELETE"):
                    for field, messages in row.errors.items():
                        errors[row.add_prefix(field)] = messages
        return errors

    @transaction.atomic
    def save(self, commit=True):
        return super().save(commit=commit)

    def _save_m2m(self):
        super()._save_m2m()
        for group in self.inline_groups.values():
            group.save()


WorkCredits = credit_rows(Work, WorkContribution)
VolumeCredits = credit_rows(Volume, VolumeContribution)
