// main.js — students will add JavaScript here as features are built

function refreshCategories() {
    var btn = document.getElementById('refresh-btn');
    if (!btn || btn.disabled) return;

    btn.disabled = true;
    btn.classList.add('is-loading');

    fetch('/refresh-categories', { method: 'POST' })
        .then(function(res) { return res.json(); })
        .then(function(data) {
            if (data.status === 'ok') {
                window.location.reload();
            } else {
                btn.disabled = false;
                btn.classList.remove('is-loading');
            }
        })
        .catch(function() {
            btn.disabled = false;
            btn.classList.remove('is-loading');
        });
}

function applyToggle(showAll) {
    var rows = document.querySelectorAll('.mock-bar-row');
    rows.forEach(function(row) {
        var idx = parseInt(row.getAttribute('data-index'), 10);
        row.style.display = (!showAll && idx > 5) ? 'none' : '';
    });
}

function initCategoryToggle() {
    var checkbox = document.getElementById('show-all-categories');
    if (!checkbox) return;
    var saved = localStorage.getItem('spendly_show_all_categories') === 'true';
    checkbox.checked = saved;
    applyToggle(saved);
    checkbox.addEventListener('change', function() {
        localStorage.setItem('spendly_show_all_categories', this.checked);
        applyToggle(this.checked);
    });
}

function onCategoryChange(select) {
    var previous = select.getAttribute('data-current');
    var txnId = select.getAttribute('data-txn-id');
    select.disabled = true;

    fetch('/transactions/' + txnId + '/category', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ category: select.value })
    })
        .then(function(res) {
            if (!res.ok) throw new Error('Request failed');
            return res.json();
        })
        .then(function(data) {
            // Dropdown shows the row's current category; "Auto" is only an action.
            select.value = data.category;
            select.setAttribute('data-current', data.category);
            select.classList.toggle('is-manual', data.is_manual);
            select.title = data.is_manual ? 'Set manually' : 'Set automatically';
        })
        .catch(function() {
            select.value = previous;
        })
        .finally(function() {
            select.disabled = false;
        });
}

function initCategorySelects() {
    document.addEventListener('change', function(e) {
        if (e.target.classList.contains('category-select')) {
            onCategoryChange(e.target);
        }
    });
}

document.addEventListener('DOMContentLoaded', function() {
    initCategoryToggle();
    initCategorySelects();
});
