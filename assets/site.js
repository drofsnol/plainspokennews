// Plain Spoken News: dark/light switch and story search. Loaded on every page.
(() => {
  const root = document.documentElement;
  const btn = document.getElementById('theme');
  const sysDark = matchMedia('(prefers-color-scheme: dark)');
  const isDark = () => (root.dataset.theme || (sysDark.matches ? 'dark' : 'light')) === 'dark';
  const label = () => {
    if (!btn) return;
    const next = isDark() ? 'light' : 'dark';
    btn.textContent = next === 'dark' ? 'Dark mode' : 'Light mode';
    btn.setAttribute('aria-label', `Switch to ${next} mode`);
  };
  if (btn) btn.addEventListener('click', () => {
    const t = isDark() ? 'light' : 'dark';
    root.dataset.theme = t;
    try { localStorage.setItem('theme', t); } catch (e) {}
    label();
  });
  sysDark.addEventListener('change', label);
  label();

  // phones: slim nameplate bar once the big one scrolls away
  const plate = document.querySelector('.plate'), mini = document.querySelector('.mini');
  if (plate && mini && 'IntersectionObserver' in window)
    new IntersectionObserver(([e]) => { const on = !e.isIntersecting; mini.classList.toggle('on', on); mini.inert = !on; }).observe(plate);
  const ms = document.querySelector('.mini-search');
  if (ms) ms.addEventListener('click', () => { scrollTo({ top: 0, behavior: 'smooth' }); setTimeout(() => document.getElementById('q')?.focus(), 300); });

  const q = document.getElementById('q'), list = document.getElementById('results'), status = document.getElementById('search-status');
  const say = t => { if (status) status.textContent = t; };  // read out by screen readers
  if (!q || !list) return;
  let index = null;
  const load = () => index || (index = fetch('/assets/search.json', { cache: 'no-cache' }).then(r => r.json()).catch(() => []));
  const esc = s => s.replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  const close = () => { list.hidden = true; list.innerHTML = ''; say(''); };
  const run = async () => {
    const words = q.value.toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) return close();
    const all = await load();
    const hits = all.map(a => {
      const head = (a.h + ' ' + a.d + ' ' + a.c).toLowerCase(), body = a.b.toLowerCase();
      let score = 0;
      for (const w of words) {
        if (head.includes(w)) score += 3; else if (body.includes(w)) score += 1; else return null;
      }
      return { a, score };
    }).filter(Boolean).sort((x, y) => y.score - x.score).slice(0, 8);
    list.innerHTML = hits.length
      ? hits.map(({ a }) => `<li><a href="${a.u}"><span class="label">${esc(a.c)} · ${esc(a.t)}</span><strong>${esc(a.h)}</strong></a></li>`).join('')
      : '<li class="none">No stories match.</li>';
    list.hidden = false;
    say(hits.length ? `${hits.length} ${hits.length === 1 ? 'story matches' : 'stories match'}. Press Enter to open the first, or Tab to the list.` : 'No stories match.');
  };
  q.addEventListener('focus', load);
  q.addEventListener('input', run);
  q.addEventListener('keydown', e => {
    if (e.key === 'Escape') { q.value = ''; close(); }
    if (e.key === 'Enter') { const first = list.querySelector('a'); if (first) location.href = first.href; }
  });
  document.addEventListener('click', e => { if (!e.target.closest('.search')) close(); });
})();
