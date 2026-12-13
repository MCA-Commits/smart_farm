/* Shared behaviour: toasts, password fields, form validation, menus. */
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
function toast(msg, err) {
  const t = document.createElement('div'); t.className = 'toast' + (err ? ' e' : ''); t.textContent = msg; $('#toasts').appendChild(t); fade(t);
}
function fade(t) { if (t.querySelector('a')) return; setTimeout(() => { t.classList.add('out'); setTimeout(() => t.remove(), 450); }, 4200); }
$$('#toasts .toast').forEach(fade);
document.addEventListener('click', e => {
  const eye = e.target.closest('[data-eye]'); if (eye) { const i = $('#' + eye.dataset.eye); i.type = i.type === 'password' ? 'text' : 'password'; eye.textContent = i.type === 'password' ? 'Show' : 'Hide'; }
  if (e.target.closest('.burger')) $('nav.top').classList.toggle('open');
  if (e.target.closest('#mn')) $('#sd').classList.toggle('open');
  const soon = e.target.closest('[data-soon]'); if (soon) { e.preventDefault(); toast((soon.dataset.soon || 'Social pages') + (soon.dataset.soon ? ' will arrive in a future release.' : ' will be linked once Agrova launches.')); }
  const op = e.target.closest('[data-open]'); if (op) $('#' + op.dataset.open).showModal();
  if (e.target.closest('[data-close]')) e.target.closest('dialog').close();
  if (e.target.matches('dialog')) e.target.close();
  const pp = e.target.closest('[data-pop]'), tgt = pp && $('#' + pp.dataset.pop);
  $$('.pop').forEach(p => { if (p !== tgt) p.hidden = true; }); if (tgt) tgt.hidden = !tgt.hidden;
});
/* password strength */
const score = p => (p.length >= 8) + (/[A-Z]/.test(p) && /[a-z]/.test(p)) + /\d/.test(p) + /[^A-Za-z0-9]/.test(p);
const mt = $('#mt'), pw = $('#password');
if (mt && pw) pw.addEventListener('input', () => {
  const s = score(pw.value), L = ['Too short', 'Weak', 'Fair', 'Good', 'Strong'], C = ['#C0392B', '#C0392B', '#E67E22', '#7CB342', '#2E7D46'];
  mt.style.width = pw.value ? Math.max(s, 1) * 25 + '%' : '0'; mt.style.background = C[s]; $('#ml').textContent = pw.value ? 'Strength: ' + L[s] : '';
});
/* client-side validation (the server validates again) */
const fm = $('#fm');
if (fm) fm.addEventListener('submit', e => {
  const kind = fm.dataset.kind, v = n => (fm.elements[n]?.value || '').trim(), bad = {};
  if (['login', 'register', 'forgot'].includes(kind) && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v('email'))) bad.email = 'Enter a valid email like name@example.com.';
  if (kind === 'login' && !fm.elements.password.value) bad.password = 'Enter your password.';
  if (kind === 'register' || kind === 'reset') {
    const p = fm.elements.password.value;
    if (p.length < 8 || score(p) < 3) bad.password = 'Use 8+ characters with upper and lower case letters and a number.';
    if (p !== fm.elements.confirm.value) bad.confirm = 'Passwords do not match.';
  }
  if (kind === 'register') {
    if (v('name').length < 2) bad.name = 'Enter your full name.';
    if (!/^\+?\d{10,14}$/.test(v('phone').replace(/[\s-]/g, ''))) bad.phone = 'Enter a valid phone number (10–14 digits).';
    if (!v('location')) bad.location = 'Enter your farm location.';
    if (!fm.elements.terms.checked) bad.terms = 'Accept the Terms and Conditions to continue.';
  }
  $$('.er', fm).forEach(x => { if (x.id.startsWith('e-')) x.textContent = ''; }); $$('input.bad', fm).forEach(i => i.classList.remove('bad'));
  Object.entries(bad).forEach(([k, m]) => { $('#e-' + k).textContent = m; fm.elements[k]?.classList?.add('bad'); });
  if (Object.keys(bad).length) { e.preventDefault(); fm.elements[Object.keys(bad)[0]]?.focus(); return; }
  const b = $('#sb'); b.textContent = 'Please wait…'; setTimeout(() => { b.disabled = true; }, 0);   // loading state; submission still goes through
});

/* Editorial reveal and registration focus feedback */
const reveals = $$('.reveal');
if ('IntersectionObserver' in window) {
  const revealObserver = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.classList.add('is-visible');
        revealObserver.unobserve(entry.target);
      }
    });
  }, { threshold: 0.12 });
  reveals.forEach(el => revealObserver.observe(el));
} else {
  reveals.forEach(el => el.classList.add('is-visible'));
}

const registerForm = $('#fm[data-kind="register"]');
if (registerForm) {
  registerForm.addEventListener('focusin', event => {
    const fieldset = event.target.closest('fieldset');
    $$('.register-form fieldset').forEach(item => item.classList.remove('is-active'));
    if (fieldset) fieldset.classList.add('is-active');
  });
  registerForm.addEventListener('focusout', event => {
    const fieldset = event.target.closest('fieldset');
    if (fieldset) fieldset.classList.remove('is-active');
  });

  registerForm.querySelectorAll('input').forEach(input => {
    input.addEventListener('input', () => input.classList.toggle('has-value', input.value.trim().length > 0));
  });
}
