(() => {
    function refresh(section) {
        const rows = section.querySelectorAll('[data-material-row]');
        let count = 0;
        for (const row of rows) {
            const removed = row.querySelector('[name$="-DELETE"]').checked;
            row.querySelector('[data-removal-label]').hidden = !removed;
            if (!removed) count++;
            const labels = [...row.querySelectorAll('select')]
                .filter(select => select.value)
                .map(select => select.selectedOptions[0].text);
            row.querySelector('[data-material-label]').textContent = labels.join(' — ') || 'New material';
        }
        section.querySelector('[data-material-count]').textContent = count;
    }

    document.addEventListener('click', event => {
        if (event.target.closest('a[href="#materials"]')) {
            const section = document.querySelector('[data-material-editor]');
            if (section) section.open = true;
        }
        const button = event.target.closest('[data-add-material]');
        if (!button) return;
        const section = button.closest('#materials');
        const total = section.querySelector('[name="materials-TOTAL_FORMS"]');
        const rows = section.querySelector('[data-material-rows]');
        const markup = section.querySelector('template').innerHTML;
        rows.insertAdjacentHTML('beforeend', markup.replaceAll('__prefix__', total.value));
        total.value = Number(total.value) + 1;
        refresh(section);
        rows.lastElementChild.querySelector('select').focus();
        total.dispatchEvent(new Event('input', {bubbles: true}));
    });

    document.addEventListener('change', event => {
        const section = event.target.closest('#materials[data-material-editor]');
        if (section) refresh(section);
    });

    const section = document.querySelector('#materials[data-material-editor]');
    if (section) {
        refresh(section);
        const target = document.getElementById(location.hash.slice(1));
        if (target && section.contains(target)) {
            section.open = true;
            if (target.matches('[data-material-row]')) target.open = true;
            target.scrollIntoView({block: 'start'});
        }
    }
})();
