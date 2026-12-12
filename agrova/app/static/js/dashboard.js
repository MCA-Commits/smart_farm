/* Dashboard: progress bars, search, interactive charts (Chart.js). */
setTimeout(() => $$('.pb i').forEach(i => i.style.width = i.dataset.w + '%'), 80);
$('#q')?.addEventListener('input', e => {
  const v = e.target.value.toLowerCase();
  $$('#cl .cr').forEach(r => r.style.display = r.dataset.s.includes(v) ? '' : 'none');
  $$('#al li').forEach(l => l.style.display = l.textContent.toLowerCase().includes(v) ? '' : 'none');
});
function charts() {
  const d = JSON.parse($('#chart-data').textContent), G = ['#1B5E35', '#4CAF50', '#A3D977', '#849487', '#6BBF59', '#2E7D46'];
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches, anim = { duration: reduce ? 0 : 900 };
  const mk = (id, cfg, has, msg) => { const c = $('#' + id); if (!has) { c.parentNode.innerHTML = '<div class="empty">' + msg + '</div>'; return; } new Chart(c, cfg); };
  const base = { responsive: true, maintainAspectRatio: false, animation: anim };
  mk('ch-crops', { type: 'doughnut', data: { labels: d.crops.labels, datasets: [{ data: d.crops.values, backgroundColor: G, borderWidth: 2 }] },
    options: { ...base, cutout: '62%', plugins: { legend: { position: 'bottom' }, tooltip: { callbacks: { label: c => ` ${c.label}: ${c.raw} acres` } } } } }, d.crops.values.length, 'Add a crop to see its share of your land.');
  mk('ch-exp', { type: 'bar', data: { labels: d.expenses.labels, datasets: [{ data: d.expenses.values, backgroundColor: '#4CAF50', borderRadius: 8 }] },
    options: { ...base, plugins: { legend: { display: false }, tooltip: { callbacks: { label: c => ' ₹' + c.raw.toLocaleString('en-IN') } } }, scales: { y: { beginAtZero: true, ticks: { callback: v => '₹' + v / 1000 + 'k' } } } } }, d.expenses.values.length, 'No expenses recorded this month.');
  mk('ch-harv', { type: 'line', data: { labels: d.harvest.labels, datasets: [{ data: d.harvest.values, borderColor: '#1B5E35', backgroundColor: 'rgba(163,217,119,.35)', fill: true, tension: .35, pointBackgroundColor: '#fff', pointBorderWidth: 2, pointRadius: 5 }] },
    options: { ...base, plugins: { legend: { display: false }, tooltip: { callbacks: { label: c => ` ${c.raw} quintals expected` } } }, scales: { y: { beginAtZero: true } } } }, d.harvest.values.length, 'Add crops with expected yield to see the forecast.');
}
if (window.Chart) charts(); else addEventListener('load', () => window.Chart ? charts() : $$('.cv').forEach(c => c.innerHTML = '<div class="empty">Charts could not load. Check your internet connection and reload.</div>'));
