from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from requests import RequestException

from catalog.forms import AuthorCreateForm, ISBNSearchForm, VolumeEntryForm, WorkCreateForm
from catalog.services.book_lookup import perform_isbn_lookup
from catalog.utils.date_parser import parse_published_date


def lookup_initial(result, isbn):
    data = result["result"]
    published = parse_published_date(data.get("published_date"))
    work = result.get("work")
    return {
        "title": data.get("title", ""),
        "isbn10": data.get("isbn_10") or (isbn if len(isbn) == 10 else ""),
        "isbn13": data.get("isbn_13") or (isbn if len(isbn) == 13 else ""),
        "publisher": data.get("publisher"),
        "publication_date": published,
        "publication_year": published.year if published else None,
        "description": data.get("description"),
        "works": [work.pk] if work else [],
        "cover_url": data.get("cover_url"),
        "volume_json": data,
    }


@login_required(login_url="account_login")
def isbn_lookup_view(request):
    form = ISBNSearchForm(request.POST if request.method == "POST" else None)
    result = None
    error = ""
    if request.method == "POST" and form.is_valid():
        isbn = form.cleaned_data["isbn"]
        try:
            result = perform_isbn_lookup(isbn)
        except LookupError:
            error = "No book found for this ISBN. Check the number or enter the volume manually."
        except (RequestException, ValueError):
            error = "The lookup service could not return book details. Try again or use manual entry."

    initial = lookup_initial(result, isbn) if result else {}
    context = {
        "form": form, "result": result, "lookup_error": error,
        "volume_form": VolumeEntryForm(initial=initial),
    }
    if request.htmx:
        return render(request, "partials/lookup_result.html", context)

    context["work_form"] = WorkCreateForm(auto_id="work_%s")
    context["author_form"] = AuthorCreateForm(auto_id="author_%s")
    return render(request, "catalog/isbn_search.html", context)
