(() => {
    const choices = document.getElementById('volume-choices');
    const rows = Array.from(choices.querySelectorAll('label'), label => ({
        label,
        text: label.textContent.toLowerCase(),
    }));
    if (!rows.length) return;

    const search = document.getElementById('filter-volumes');
    const status = document.getElementById('selection-status');
    document.getElementById('volume-search').hidden = false;

    function update() {
        const query = search.value.trim().toLowerCase();
        let matches = 0;
        for (const {label, text} of rows) {
            const visible = text.includes(query);
            label.classList.toggle('d-flex', visible);
            label.hidden = !visible;
            if (visible) matches++;
        }
        const selected = choices.querySelectorAll('input:checked').length;
        status.textContent = `${selected} selected · ${matches} of ${rows.length} shown`;
    }

    search.addEventListener('keydown', event => {
        if (event.key === 'Enter') event.preventDefault();
    });
    search.addEventListener('input', update);
    const editors = document.getElementById('item-editors');
    const template = document.getElementById('item-template');
    choices.addEventListener('change', event => {
        const checkbox = event.target;
        const id = checkbox.value;
        const matches = editors.querySelectorAll(`[data-volume="${id}"]`);
        if (checkbox.checked && !matches.length) {
            const row = template.content.firstElementChild.cloneNode(true);
            row.dataset.volume = id;
            row.querySelector('[data-title]').textContent = checkbox.closest('label').textContent.trim();
            for (const element of row.querySelectorAll('[name], [id], [for]')) {
                for (const attr of ['name', 'id', 'for']) {
                    if (element.hasAttribute(attr)) {
                        element.setAttribute(attr, element.getAttribute(attr).replaceAll('__id__', id));
                    }
                }
            }
            editors.append(row);
        }
        for (const row of matches) {
            row.hidden = row.disabled = !checkbox.checked;
        }
        update();
    });
    update();
})();
