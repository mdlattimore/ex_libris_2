# Contributor guide

## Adding and editing people

From the dashboard, open **Contributors**. Search for an existing person first. Staff can use **+ Add contributor** for the full page or **Quick add** for a dialog. Both accept a full name, birth and death dates, nationality, image URL and biography. Only the name is required. Use YYYY-MM-DD for dates.

Saving the full page returns to the directory. Quick add opens the saved profile. From a profile, choose **Edit contributor** to revise personal details. Saving an edit keeps the existing profile URL. A new person appears under **All roles** until you assign a credit.

The name matching rule uses initials and surname. If two different people share that key, the form reports a conflict. Check the existing record before editing it.

## Adding a work or volume

Use **Work contributors** for credits shared by editions, such as the original authors. Use **Volume contributors** for people credited on one edition, such as its translators. You can edit these rows on both create and update pages, including **Add work** inside manual or ISBN volume entry.

1. Select a person in the blank row. **New contributor** saves a person immediately and selects them in the first free row in that section. If all rows are filled, it adds a row.
2. Choose the role. New work rows default to Author. Volume rows require an explicit choice.
3. Set the position within that role, starting at 1. Use **Add contribution** for each additional credit. One person may have several roles, one row per role.
4. Check **Remove** to drop a credit on save. Uncheck it before saving to keep the credit. The contributor profile remains available.
5. Save the work or volume. A newly created person remains in the directory even if you cancel the parent form.

Choose a primary work for the volume byline. The top **Add contributor** shortcut on the volume entry page prepares a person for the next work. Use **New contributor** in the volume section for a direct edition credit.

Removing or reassigning the last work author also clears the old author link on that work so the legacy byline cannot reappear. Neither person record is deleted.

## Entering a book in Django admin

1. Open **Contributors** and search for each person before adding them. Use one record per person across works, editions and roles.
2. Open **Works** and select the work.
3. In **Work contributions**, select a contributor. The inline defaults to **Author**. Add a row for each coauthor and set **Position** to 1, 2, 3 in byline order. Save the work.
4. Open **Volumes**. Link the work under **Works** and select it as **Primary work** if its byline should head the volume page.
5. Under **Volume contributions**, add the people credited for this edition. Choose a role for each row. Start positions at 1 within each role. Save and check the public volume page.
6. Follow a contributor link to verify the person's biography, works and direct edition credits.

A person with two roles needs two rows. Reuse the same contributor. Equal positions are resolved by contribution ID. Avoid duplicate rows for the same role and person.

## Example — The Divine Comedy

| Record | Person | Role | Position |
| --- | --- | --- | --- |
| Work | Dante Alighieri | Author | 1 |
| Volume | Henry Wadsworth Longfellow | Translator | 1 |
| Volume | Gustave Doré | Illustrator | 1 |

For another edition, link the same work and enter only the credits specific to that edition. Dante appears through the work. His profile lists the work under Contributions → Author. Volumes on the shelves includes editions containing his works and volumes that credit him directly. Role labels beneath covers indicate direct edition credits.

For an anthology, assign authors to their individual works and the anthology editor to the volume. Each work shows its own byline in **Works in this volume**. The main byline uses the primary work or, if absent, the first work by sort title. With no linked work the byline reads Anonymous. Direct volume authors appear in a separate role group.

## Transition from Author

Existing records were left intact. The work byline falls back to the legacy author until the first Author contribution is saved. Enter the complete byline together because the fallback is then replaced. An editor alone does not replace the fallback.

New works do not require a legacy Author. The author directory opens the contributor list filtered by role. Work and volume searches include coauthors. Author sorting uses the first credited author. Legacy author links remain available as a fallback. The import command skips works that already have author credits.

## Template reference

| Expression | Result |
| --- | --- |
| `work.display_authors` | People in byline order, including the legacy fallback when needed |
| `volume.display_authors` | People from the selected work's byline |
| `work.authors` | Work contribution rows for authors only |
| `volume.authors` | Direct volume author rows only |
| `volume.translators` | Translation rows in position order |
| `contributors_by_role.editor` | People credited as editors in VolumeDetailView |
| `work.contributions.all` | All direct work credits |
| `volume.contributions.all` | All direct edition credits |

Both models expose authors, editors, translators, illustrators, compilers and others as lists of contribution rows. Use the related manager for database filtering. Role keys are author, editor, translator, illustrator, compiler and other.

```django
{% include "partials/_byline.html" with people=work.display_authors %}

{% for credit in volume.translators %}
    <a href="{{ credit.contributor.get_absolute_url }}">{{ credit.contributor.full_name }}</a>
{% endfor %}
```

The detail views prefetch credits with their people. For another view, use the same ordered queryset so the shared credits partial can group adjacent roles.

```python
from django.db.models import Prefetch
from catalog.models import Work, WorkContribution

works = Work.objects.select_related("author").prefetch_related(
    Prefetch("contributions", queryset=WorkContribution.with_contributors())
)
```

Use VolumeContribution.with_contributors() for direct volume credits. Querying the related manager with filter() issues a separate query even after prefetching.
