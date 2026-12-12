/* Botanical animation system: leaves fall from any interactive control. Never blocks the click. */
(function () {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const COLORS = ['#1B5E35', '#4CAF50', '#A3D977', '#6BBF59'];
  const LEAF = '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M5 19C5 9 11 4 20 4c0 9-5 15-15 15z"/></svg>';
  window.Botanical = {
    burst(el, count) {
      if (reduce.matches || !el.animate) return;
      const r = el.getBoundingClientRect(), n = count || 6 + Math.floor(Math.random() * 4);
      for (let i = 0; i < n; i++) {
        const l = document.createElement('div'); l.className = 'leaf'; l.setAttribute('aria-hidden', 'true'); l.innerHTML = LEAF;
        l.style.color = COLORS[i % COLORS.length]; l.style.left = r.left + r.width * (0.2 + Math.random() * 0.6) + 'px'; l.style.top = r.top + r.height / 2 + 'px';
        document.body.appendChild(l);
        const s = 0.6 + Math.random() * 0.9, dx = (Math.random() - 0.5) * 130, dy = 70 + Math.random() * 110, rot = (Math.random() - 0.5) * 620;
        l.animate([{ transform: `translate(0,-14px) rotate(0) scale(${s * 0.4})`, opacity: 1 },
          { transform: `translate(${dx * 0.5}px,${dy * 0.3}px) rotate(${rot * 0.4}deg) scale(${s})`, opacity: 1, offset: 0.35 },
          { transform: `translate(${dx}px,${dy}px) rotate(${rot}deg) scale(${s})`, opacity: 0 }],
          { duration: 600 + Math.random() * 600, easing: 'cubic-bezier(.3,.6,.5,1)' }).onfinish = () => l.remove();
      }
    }
  };
  document.addEventListener('pointerdown', e => { const t = e.target.closest('.btn,.nv,.ib,.av,button.burger'); if (t) window.Botanical.burst(t); }, { passive: true });
})();
