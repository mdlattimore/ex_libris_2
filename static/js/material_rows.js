(() => {
    function refresh(section) {
        const rows = section.querySelectorAll('[data-inline-row]');
        let count = 0;
        for (const row of rows) {
            const removed = row.querySelector('[name$="-DELETE"]').checked;
            row.querySelector('[data-removal-label]').hidden = !removed;
            if (!removed) count++;
            const labels = [...row.querySelectorAll('select')]
                .filter(select => select.value)
                .map(select => select.selectedOptions[0].text);
            row.querySelector('[data-inline-label]').textContent = labels.join(' — ') || section.dataset.inlineEditor;
        }
        section.querySelector('[data-inline-count]').textContent = count;
    }

    document.addEventListener('click', event => {
        const link = event.target.closest('a[href^="#"]');
        const editor = link && document.getElementById(link.hash.slice(1));
        if (editor?.matches('[data-inline-editor]')) editor.open = true;
        const button = event.target.closest('[data-add-inline]');
        if (!button) return;
        const section = button.closest('[data-inline-editor]');
        const total = section.querySelector('[name$="-TOTAL_FORMS"]');
        const rows = section.querySelector('[data-inline-rows]');
        const markup = section.querySelector('template').innerHTML;
        rows.insertAdjacentHTML('beforeend', markup.replaceAll('__prefix__', total.value));
        total.value = Number(total.value) + 1;
        refresh(section);
        rows.lastElementChild.querySelector('select').focus();
        total.dispatchEvent(new Event('input', {bubbles: true}));
    });

    document.addEventListener('change', event => {
        const section = event.target.closest('[data-inline-editor]');
        if (section) refresh(section);
    });

    for (const section of document.querySelectorAll('[data-inline-editor]')) {
        refresh(section);
        const target = document.getElementById(location.hash.slice(1));
        if (target && section.contains(target)) {
            section.open = true;
            if (target.matches('[data-inline-row]')) target.open = true;
            target.scrollIntoView({block: 'start'});
        }
    }
})();
