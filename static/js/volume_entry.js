(() => {
    const root = document.getElementById('volume-entry');
    const workDialog = root.querySelector('#work-dialog');
    const authorDialog = root.querySelector('#author-dialog');
    const result = root.querySelector('#lookup-result');
    const notice = root.querySelector('#entry-notice');
    const pendingWorks = [];
    let dirty = false;

    function selectOption(select, id, title, selected) {
        let option = Array.from(select.options).find(item => item.value === String(id));
        if (!option) {
            option = new Option(title, id);
            select.add(option);
        }
        if (selected) option.selected = true;
    }

    function linkWork(work) {
        const form = result.querySelector('#manual-form');
        if (!form) {
            pendingWorks.push(work);
            notice.textContent = 'Saved “' + work.title + '”. It will be selected when you open the volume form.';
            return;
        }
        const fields = form.elements;
        selectOption(fields.works, work.id, work.title, true);
        selectOption(fields.primary_work, work.id, work.title, !fields.primary_work.value && fields.works.selectedOptions.length === 1);
        dirty = true;
    }

    function confirmReplace() {
        return !dirty || window.confirm('Discard unsaved changes to this volume?');
    }

    root.addEventListener('htmx:beforeRequest', event => {
        if (!confirmReplace()) event.preventDefault();
        else notice.textContent = '';
    });
    // The widget's inline script looks up its elements by ID during insertion.
    // Remove the old IDs before HTMX inserts another editor into the same target.
    root.addEventListener('htmx:beforeSwap', event => {
        if (event.detail.target !== result || !event.detail.shouldSwap) return;
        result.querySelector('#id_volume_json')?.jsonEditor?.destroy?.();
        result.replaceChildren();
    });
    root.addEventListener('htmx:afterSwap', event => {
        if (event.detail.target !== result) return;
        dirty = false;
        if (result.querySelector('#manual-form')) pendingWorks.splice(0).forEach(linkWork);
    });
    root.addEventListener('htmx:afterRequest', event => {
        if (event.detail.failed) notice.textContent = 'Could not load the form. Please try again.';
    });

    root.addEventListener('input', event => {
        if (event.target.closest('#manual-form')) dirty = true;
    });
    root.addEventListener('click', event => {
        const button = event.target.closest('button');
        if (!button) return;
        if (button.dataset.open) {
            const dialog = document.getElementById(button.dataset.open);
            clearErrors(dialog.querySelector('form'));
            dialog.showModal();
            dialog.scrollTop = 0;
            dialog.querySelector('input:not([type=hidden])').focus();
        } else if (button.hasAttribute('data-close')) {
            button.closest('dialog').close();
        } else if (button.hasAttribute('data-cancel') && confirmReplace()) {
            window.history.back();
        }
    });

    function clearErrors(form) {
        form.querySelector('[data-errors]').replaceChildren();
        form.querySelectorAll('[data-entry-error]').forEach(node => node.remove());
        form.querySelectorAll('[aria-invalid=true]').forEach(field => {
            field.removeAttribute('aria-invalid');
            field.classList.remove('is-invalid');
        });
    }

    function showErrors(form, errors) {
        const alert = form.querySelector('[data-errors]');
        let first;
        for (const [name, messages] of Object.entries(errors)) {
            const field = form.elements.namedItem(name);
            if (!field || field.type === 'hidden' || name === 'volume_json') {
                alert.append(document.createTextNode(messages.join(' ') + ' '));
                continue;
            }
            const details = field.closest('details');
            if (details) details.open = true;
            field.setAttribute('aria-invalid', 'true');
            field.classList.add('is-invalid');
            const message = document.createElement('div');
            message.dataset.entryError = '';
            message.className = 'invalid-feedback d-block';
            message.textContent = messages.join(' ');
            field.after(message);
            first ||= field;
        }
        if (!alert.textContent) alert.textContent = 'Check the highlighted fields and try again.';
        if (first) first.focus();
        else alert.scrollIntoView({block: 'center'});
    }

    root.addEventListener('submit', async event => {
        const form = event.target;
        const kind = form.dataset.entry;
        if (!kind) return;
        event.preventDefault();
        if (form.getAttribute('aria-busy') === 'true') return;
        clearErrors(form);
        if (kind === 'volume') {
            const editor = form.querySelector('#id_volume_json')?.jsonEditor;
            if (editor) {
                try {
                    form.elements.volume_json.value = JSON.stringify(editor.get());
                } catch {
                    form.querySelector('#lookup-data').open = true;
                    showErrors(form, {volume_json: ['Check the JSON in Lookup data before saving.']});
                    return;
                }
            }
        }
        const data = new FormData(form);
        const dialog = form.closest('dialog');
        const controls = form.querySelectorAll('button:not(:disabled)');
        controls.forEach(button => button.disabled = true);
        form.setAttribute('aria-busy', 'true');
        try {
            const response = await fetch(form.action, {
                method: 'POST', body: data,
                headers: {'HX-Request': 'true', 'X-Volume-Entry': '1'}
            });
            const redirect = response.headers.get('HX-Redirect');
            if (response.ok && redirect) {
                window.location.assign(redirect);
                return;
            }
            const saved = await response.json();
            if (saved.errors) return showErrors(form, saved.errors);
            if (!response.ok || !saved.id) throw new Error('Unexpected save response');
            if (kind === 'author') {
                selectOption(workDialog.querySelector('[name=author]'), saved.id, saved.name, true);
                if (!workDialog.open) notice.textContent = saved.name + ' saved and selected for the next work.';
            } else {
                linkWork(saved);
            }
            form.reset();
            form.querySelectorAll('.markdownx-preview').forEach(preview => preview.replaceChildren());
            dialog.close();
        } catch {
            showErrors(form, {__all__: ['Could not confirm the save. Check your connection and sign-in before retrying.']});
        } finally {
            controls.forEach(button => button.disabled = false);
            form.removeAttribute('aria-busy');
        }
    });
    for (const dialog of [workDialog, authorDialog]) {
        dialog.addEventListener('cancel', event => {
            if (dialog.querySelector('[aria-busy=true]')) event.preventDefault();
        });
    }
})();
