(() => {
    const addedPeople = new Map();

    function addOptions(select) {
        for (const [id, name] of addedPeople) {
            if (![...select.options].some(option => option.value === id)) {
                select.add(new Option(name, id));
            }
        }
    }

    function addRow(section) {
        const total = section.querySelector('[name$="-TOTAL_FORMS"]');
        const rows = section.querySelector('[data-rows]');
        const row = section.querySelector('template').content.cloneNode(true);
        for (const element of row.querySelectorAll('[name], [id], [for]')) {
            for (const attr of ['name', 'id', 'for']) {
                if (element.hasAttribute(attr)) {
                    element.setAttribute(attr, element.getAttribute(attr).replaceAll('__prefix__', total.value));
                }
            }
        }
        const select = row.querySelector('[name$="-contributor"]');
        addOptions(select);
        rows.append(row);
        total.value = Number(total.value) + 1;
        return select;
    }

    document.addEventListener('click', event => {
        const button = event.target.closest('[data-add-credit]');
        if (button) addRow(button.closest('[data-credits]')).focus();
    });

    document.addEventListener('contributorSaved', event => {
        const {id, name, section} = event.detail;
        addedPeople.set(String(id), name);
        document.querySelectorAll('[data-credit] select[name$="-contributor"]').forEach(addOptions);
        const group = document.getElementById(section);
        if (!group) return;
        const blank = [...group.querySelectorAll('[name$="-contributor"]')].find(select =>
            !select.value && !select.closest('[data-credit]').querySelector('[name$="-DELETE"]').checked
        );
        const select = blank || addRow(group);
        select.value = String(id);
        select.dispatchEvent(new Event('input', {bubbles: true}));
        if (group.closest('dialog:not([open])')) {
            document.getElementById('entry-notice').textContent = name + ' selected for the next work.';
        }
    });

    document.addEventListener('htmx:afterSwap', event => {
        event.detail.target.querySelectorAll('[data-credit] select[name$="-contributor"]').forEach(addOptions);
    });

    // The nested work dialog is reused for the next work without a page reload.
    document.addEventListener('reset', event => {
        if (event.target.dataset.entry !== 'work') return;
        const group = event.target.querySelector('[data-credits]');
        group.querySelector('[data-rows]').replaceChildren();
        group.querySelector('[name$="-TOTAL_FORMS"]').value = 0;
        addRow(group);
    });
})();
