# catalog/forms.py
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Row, Column, HTML, Submit, Div
from django import forms
from markdownx.widgets import MarkdownxWidget
from .contribution_forms import VolumeCredits, WithCredits, WorkCredits
from django_json_widget.widgets import JSONEditorWidget

from .utils.fuzzy_matching import normalize_name
from .models import VolumeBibliographyReference, AccompanyingMaterial, Showcase, ShowcaseItem, Volume, Work, Author, DevNote, Contributor

from crispy_forms.layout import Submit, Layout, Row, Column, HTML, Field


class ShowcaseVolumes(forms.ModelMultipleChoiceField):
    def label_from_instance(self, volume):
        details = [str(volume), volume.publication_year, volume.isbn13 or volume.isbn10, f"#{volume.pk}"]
        return " · ".join(str(value) for value in details if value)


class ShowcaseItemForm(forms.ModelForm):
    order = forms.IntegerField(required=False, min_value=0, max_value=2147483647,
                               widget=forms.NumberInput(attrs={"placeholder": "Auto", "class": "form-control"}))

    class Meta:
        model = ShowcaseItem
        fields = ("order", "commentary")
        widgets = {"commentary": MarkdownxWidget(attrs={"rows": 3, "class": "form-control"})}

    def clean_order(self):
        return self.cleaned_data["order"] or 0


class ShowcaseForm(forms.ModelForm):
    name = forms.CharField(max_length=255)
    volumes = ShowcaseVolumes(
        queryset=Volume.objects.select_related("book_set").only(
            "title", "edition", "publication_year", "isbn13", "isbn10", "volume_number", "book_set__title",
        ).order_by("sort_title", "pk"),
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )

    class Meta:
        model = Showcase
        fields = ("name", "description", "volumes")
        widgets = {"description": MarkdownxWidget(attrs={"rows": 6})}
        help_texts = {"description": "Use Markdown for formatting. A live preview appears below the editor."}


class PricingForm(forms.Form):
    MODE_NET = "net"
    MODE_PRICE = "price"
    MODE_CHOICES = [
        (MODE_NET, "Calculate net proceeds from listing price"),
        (MODE_PRICE, "Calculate listing price from desired net proceeds"),
    ]

    mode = forms.ChoiceField(choices=MODE_CHOICES, widget=forms.RadioSelect,
                             label="Calculator Mode")

    input_number = forms.FloatField(
        label="Input",
        help_text="Enter listing price (if calculating net) OR desired net proceeds (if calculating price)."
    )

    tax_rate = forms.FloatField(label="Sales tax (%)", initial=7.5)
    shipping = forms.FloatField(label="Shipping ($)", initial=6.72)
    ebay_comm = forms.FloatField(label="eBay fee (%)", initial=15.3)
    xaction_fee = forms.FloatField(label="Transaction fee ($)", initial=0.30)



class VolumeInlineRows(forms.BaseInlineFormSet):
    def add_fields(self, form, index):
        super().add_fields(form, index)
        form.fields["id"].queryset = self.get_queryset()


VolumeMaterials = forms.inlineformset_factory(
    Volume, AccompanyingMaterial, formset=VolumeInlineRows, extra=0, can_delete=True,
    fields=("material_type", "origin", "description", "date", "original_location",
            "current_location", "condition", "notes"),
    widgets={field: forms.Textarea(attrs={"rows": 3}) for field in ("description", "condition", "notes")},
)


VolumeReferences = forms.inlineformset_factory(
    Volume, VolumeBibliographyReference, formset=VolumeInlineRows, extra=0, can_delete=True,
    fields=("bibliography", "reference_detail"),
)


class VolumeForm(WithCredits, forms.ModelForm):
    credit_formset = VolumeCredits

    class Meta:
        model = Volume
        fields = [
            'title',
            'bookshelves',
            'works',
            'primary_work',
            'book_set',
            'volume_number',
            'publisher',
            'publication_date',
            'publication_year',
            'isbn13',
            'isbn10',
            'volume_content_type',
            'volume_edition_type',
            'illustrator',
            'edition',
            'description',
            'binding',
            'condition',
            'dust_jacket',
            'dust_jacket_condition',
            'cover_url',
            'notes',
            'acquisition_date',
            'acquisition_year',
            'source',
            'price',
            'acquisition_cost',
            'estimated_value',
            'edition_notes',
            'volume_json',
            'disposition',
            'disposition_date',
            'recipient',
            'sales_price',
            'shipping_charged',
            'shipping_cost',
        ]

        widgets = {
            "volume_json": JSONEditorWidget(
                options={
                    "mode": "code",  # start in "code" view
                    "modes": ["tree", "code"],
                    "search": True,
                }
            ),
        }

    def _inline(self, factory, prefix, label):
        submitted = self.is_bound and any(key.startswith(f"{prefix}-") for key in self.data)
        rows = factory(data=self.data if submitted else None, instance=self.instance, prefix=prefix)
        if submitted:
            self.inline_groups[label] = rows
        return rows

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.materials = self._inline(VolumeMaterials, "materials", "accompanying materials")
        self.references = self._inline(VolumeReferences, "references", "bibliography references")
        self.fields['works'].label = "Works"
        self.helper = FormHelper()
        self.helper.form_tag = False
        self.helper.layout = Layout(
            Row(
                HTML("""<h5 class="fw-light 
                text-decoration-underline">Bibliographic 
                Information</h5>""")
            ),
            Row(
                Column("title", css_class="form-group col-md-4 mb-0")
            ),
            Row(
                Column("bookshelves", css_class="form-group col-md-3 mb-0"),
                Column("book_set", css_class="form-group col-md-3 mb-0"),
                Column("volume_number", css_class="form-group col-md-2 mb-0"),
            ),
            Row(
                Column("works", css_class="form-group col-md-4 mb-0"),
                Column("primary_work", css_class="form-group col-md-4 mb-0"),
            ),

            Row(
                Column("publisher", css_class="form-group col-md-4 mb-0"),
                Column("publication_date", css_class="form-group col-md-4 "
                                                     "mb-0"),
                Column("publication_year", css_class="form-group col-md-4 "),
            ),
            Row(
                Column("isbn13", css_class="form-group col-md-4 mb-0"),
                Column("isbn10", css_class="form-group col-md-4 "),
            ),
            Row(
                Column("volume_content_type",
                       css_class="form-group col-md-4 mb-0"),
                Column("volume_edition_type",
                       css_class="form-group col-md-4 mb-0"),
                Column("volume_url", css_class="form-group col-md-4 mb-0"),
            ),
            Row(
                Column("edition", css_class="form-group col-md-4 mb-0"),
                Column("illustrator", css_class="form-group col-md-4 mb-0"),
            ),
            Row(
                Column("description", css_class="form-group col-md-6 mb-0"),
            ),
            Row(
                HTML("""<h5 class="fw-light 
                        text-decoration-underline">Description and 
                        Condition</h5>""")
            ),
            Row(
                Column("binding", css_class="form-group col-md-3 mb-0"),
                Column("condition", css_class="form-group col-md-3 mb-0"),
                Column("dust_jacket", css_class="form-group col-md-3 mb-0"),
                Column("dust_jacket_condition", css_class="form-group "
                                                          "col-md-3 mb-0"),
            ),
            Row(
                Column("notes", css_class="form-group col-md-6 mb-0"),
                Column("cover_url", css_class="form-group col-md-6 mb-0"),
            ),
            Row(
                HTML("""<h5 class="fw-light">Collection Data<h5> """)
            ),
            Row(
                Column("acquisition_date",
                       css_class="form-group col-md-4 mb-0"),
                Column(
                    "acquisition_year", css_class="form-group col-md-4 mb-0"
                ),
                Column("source", css_class="form-group col-md-4 mb-0"),
            ),
            Row(
                Column("price", css_class="form-group col-md-4 mb-0"),
                Column("acquisition_cost", css_class="form-group col-md-4 "
                                                     "mb-0"),

                Column("estimated_value", css_class="form-group col-md-4 mb-0"),
            ),
            Row(
                Column("edition_notes", css_class="form-group col-md-5 mb-0"),
                Column("volume_json", css_class="form-group col-md-7 mb-0"),
            ),
            Row(
                HTML("""<h5 class="fw-light">Disposition<h5> """)
            ),
            Row(
                Column("disposition", css_class="form-group col-md-6 mb-0"),
                Column("disposition_date", css_class="form-group col-md-6 mb-0"),
            ),
            Row(
                Column("recipient", css_class="form-group col-md-6 mb-0"),
            ),
            Row(
                Column("sales_price", css_class="form-group col-md-6 mb-0"),
            ),
            Row(
                Column("shipping_charged", css_class="form-group col-md-6 mb-0"),
            ),
            Row(
                Column("shipping_cost", css_class="form-group col-md-6 mb-0"),
            ),
            Row(
                Column(
                Submit(
                    "submit",
                    "Save",
                    css_class="form-group btn btn-primary col-md-1 mb-0",
                ),
                HTML('<span class="form-group col-md-1 mb-0"></span>'),
                HTML('<a onclick="window.history.back()" class="btn '
                     'btn-danger col-md-1">Cancel</a>')
            )))


class WorkCreateForm(WithCredits, forms.ModelForm):
    credit_formset = WorkCredits

    def clean(self):
        data = super().clean()
        # An explicitly removed byline must not reappear via the legacy fallback.
        if self.instance.author_id and any(
            row.initial.get("role") == "author" for row in self.credits.initial_forms
        ) and not any(
            row.cleaned_data.get("role") == "author" and not row.cleaned_data.get("DELETE")
            for row in self.credits.forms
        ):
            self.instance.author = None
        return data

    class Meta:
        model = Work
        exclude = ["slug", "sort_title", "author"]


class AuthorCreateForm(forms.ModelForm):
    class Meta:
        model = Author
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.fields["full_name"].label = "Full Name"
        self.fields["dob"].label = "Date of Birth"
        self.fields["dod"].label = "Date of Death"
        self.fields["author_image_url"].label = "Author Image URL"

        self.helper.layout = Layout(
            Row(
                Column('full_name', css_class="form-group col-md-6 mb-0"),
            ),
            Row(
                Column('dob', css_class="form-group col-md-3 mb-0"),
                Column('dod', css_class="form-group col-md-3 mb-0"),
            ),
            Row(
                Column("nationality", css_class="form-group col-md-3 mb-0"),
                Column("author_image_url", css_class="form-group col-md-3 mb-0"),
            ),
            Row(
                Column("bio", css_class="form-group col-md-8 mb-0"),
            ),
            Row(

                Submit(
                    "submit",
                    "Save",
                    css_class="form-group btn btn-primary col-md-1 mb-0",
                ),
                HTML('<span class="form-group col-md-1 mb-0"></span>'),
                HTML(
                    '<a href="javascript:javascript:history.go(-1)" class="form-group btn btn-danger col-md-1">Cancel</a>'
                ),
        ))


class ContributorCreateForm(forms.ModelForm):
    class Meta:
        model = Contributor
        fields = ("full_name", "dob", "dod", "nationality", "author_image_url", "bio")
        labels = {
            "full_name": "Full name",
            "dob": "Date of birth",
            "dod": "Date of death",
            "author_image_url": "Portrait URL",
            "bio": "Biography",
        }
        widgets = {
            "dob": forms.DateInput(attrs={"placeholder": "YYYY-MM-DD"}, format="%Y-%m-%d"),
            "dod": forms.DateInput(attrs={"placeholder": "YYYY-MM-DD"}, format="%Y-%m-%d"),
        }

    def clean_full_name(self):
        name = self.cleaned_data["full_name"]
        try:
            match_name = normalize_name(name)
        except (IndexError, ValueError):
            raise forms.ValidationError("Enter a valid contributor name.")
        if not match_name or len(match_name) > Contributor._meta.get_field("match_name").max_length:
            raise forms.ValidationError("Enter a valid name with a shorter search key.")
        if Contributor.objects.exclude(pk=self.instance.pk).filter(match_name=match_name).exists():
            raise forms.ValidationError("A contributor with this name already exists.")
        return name


def normalize_entry_isbn(value, length=None):
    number = "".join(value.split()).replace("-", "").upper()
    valid = (
        len(number) == 13 and number.isdecimal()
        or len(number) == 10 and number[:9].isdecimal()
        and (number[-1].isdecimal() or number[-1] == "X")
    )
    if not valid or (length and len(number) != length):
        message = f"Enter an ISBN-{length}." if length else "Enter an ISBN-10 or ISBN-13."
        raise forms.ValidationError(message)
    return number


class ISBNSearchForm(forms.Form):
    isbn = forms.CharField(max_length=32, label="ISBN")

    def clean_isbn(self):
        return normalize_entry_isbn(self.cleaned_data["isbn"])


class VolumeEntryForm(VolumeForm):
    """Creation-only labels and validation for the ISBN and manual entry forms."""

    isbn10 = forms.CharField(max_length=32, required=False, label="ISBN-10")
    isbn13 = forms.CharField(max_length=32, required=False, label="ISBN-13")

    def clean_isbn10(self):
        value = self.cleaned_data["isbn10"]
        return normalize_entry_isbn(value, 10) if value else None

    def clean_isbn13(self):
        value = self.cleaned_data["isbn13"]
        return normalize_entry_isbn(value, 13) if value else None


class DevNoteCreateForm(forms.ModelForm):
    class Meta:
        model = DevNote
        exclude = ['user', 'referring_url', 'updated_at']