// main.js — small helpers shared by all pages (toasts, dashboard interactions).

// --- Toasts -----------------------------------------------------------

function dismissToast(toast) {
    toast.classList.add('is-hiding');
    setTimeout(function() { toast.remove(); }, 250);
}

function scheduleToastDismissal() {
    document.querySelectorAll('.flash:not([data-timer])').forEach(function(toast) {
        toast.dataset.timer = '1';
        setTimeout(function() { if (toast.isConnected) dismissToast(toast); }, 5000);
    });
}

document.addEventListener('click', function(e) {
    if (e.target.classList.contains('flash-close')) {
        dismissToast(e.target.closest('.flash'));
    }
});

// --- Dashboard (HTMX) ---------------------------------------------------

// Reload the dashboard in place, keeping the current filter in the URL.
function reloadDashboard() {
    return htmx.ajax('GET', window.location.href, {
        target: '#dashboard', select: '#dashboard', swap: 'outerHTML'
    });
}

// Reload only the charts (used after a single category change).
function reloadCharts() {
    return htmx.ajax('GET', window.location.href, {
        target: '.chart-column', select: '.chart-column', swap: 'outerHTML'
    });
}

document.addEventListener('htmx:afterRequest', function(e) {
    var elt = e.detail.elt;
    if (elt && elt.id === 'refresh-btn') {
        elt.classList.remove('is-loading');
        if (e.detail.successful) reloadDashboard();
    }
});

document.addEventListener('htmx:beforeRequest', function(e) {
    if (e.detail.elt && e.detail.elt.id === 'refresh-btn') {
        e.detail.elt.classList.add('is-loading');
    }
});

// Upload progress bar
document.addEventListener('htmx:xhr:progress', function(e) {
    var bar = document.getElementById('upload-progress');
    if (bar && e.detail.lengthComputable) {
        bar.hidden = false;
        bar.value = (e.detail.loaded / e.detail.total) * 100;
    }
});

// --- Manual category change ---------------------------------------------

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
            reloadCharts();
        })
        .catch(function() {
            select.value = previous;
        })
        .finally(function() {
            select.disabled = false;
        });
}

document.addEventListener('change', function(e) {
    if (e.target.classList.contains('category-select')) {
        onCategoryChange(e.target);
    }
});

document.addEventListener('DOMContentLoaded', scheduleToastDismissal);
document.addEventListener('htmx:afterSettle', scheduleToastDismissal);
