// charts.js — draws the dashboard charts from the JSON embedded in #chart-data.
// Re-runs after every HTMX swap so filtering/uploading keeps the charts in sync.

var CATEGORY_COLORS = ['#1a472a', '#c17f24', '#5b7fa6', '#8b5e83', '#4f9d82',
                       '#b5543c', '#7a8f3a', '#3f6f9e', '#d1a13b', '#6b5b95'];
var MISC_COLOR = '#9e9e9e';
var charts = {};

function categoryColor(index, isMisc) {
    return isMisc ? MISC_COLOR : CATEGORY_COLORS[index % CATEGORY_COLORS.length];
}

function formatRupees(value) {
    return '\u20B9' + Number(value).toLocaleString('en-IN', { maximumFractionDigits: 0 });
}

function destroyChart(name) {
    if (charts[name]) {
        charts[name].destroy();
        delete charts[name];
    }
}

function drawCategoryChart(data) {
    destroyChart('category');
    var canvas = document.getElementById('category-chart');
    if (!canvas || !data.categories.length) return;

    var colors = data.categories.map(function(c, i) { return categoryColor(i, c.is_misc); });
    charts.category = new Chart(canvas, {
        type: 'doughnut',
        data: {
            labels: data.categories.map(function(c) { return c.name; }),
            datasets: [{ data: data.categories.map(function(c) { return c.value; }),
                         backgroundColor: colors, borderWidth: 2, borderColor: '#fff' }]
        },
        options: {
            cutout: '62%',
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: { callbacks: { label: function(ctx) {
                    return ' ' + ctx.label + ': ' + formatRupees(ctx.parsed);
                } } }
            }
        }
    });

    // Colour the HTML legend swatches to match the doughnut
    document.querySelectorAll('.legend-swatch').forEach(function(el) {
        el.style.background = categoryColor(parseInt(el.dataset.index, 10), el.dataset.misc === '1');
    });
}

function drawMonthlyChart(data) {
    destroyChart('monthly');
    var canvas = document.getElementById('monthly-chart');
    if (!canvas || !data.monthly.length) return;

    charts.monthly = new Chart(canvas, {
        type: 'bar',
        data: {
            labels: data.monthly.map(function(m) { return m.month; }),
            datasets: [{ data: data.monthly.map(function(m) { return m.value; }),
                         backgroundColor: '#1a472a', borderRadius: 4 }]
        },
        options: {
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: { callbacks: { label: function(ctx) { return ' ' + formatRupees(ctx.parsed.y); } } }
            },
            scales: {
                x: { grid: { display: false } },
                y: { ticks: { callback: formatRupees }, grid: { color: '#eeebe4' } }
            }
        }
    });
}

function initCharts() {
    var el = document.getElementById('chart-data');
    if (!el || typeof Chart === 'undefined') return;
    var data = JSON.parse(el.textContent);
    drawCategoryChart(data);
    drawMonthlyChart(data);
}

document.addEventListener('DOMContentLoaded', initCharts);
document.addEventListener('htmx:afterSettle', initCharts);
