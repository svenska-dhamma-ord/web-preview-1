const norm = s => s.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '').replace(/[\s\-'’]/g, '');
// Sökdatan hämtas första gången någon söker (som script, så att det fungerar även när sidan öppnas från disken).
const SV = (document.currentScript && document.currentScript.src.indexOf('?') > -1) ? '?' + document.currentScript.src.split('?')[1] : '';
let data = null;
const last = upp => data || (data = window.SOK_DATA ? Promise.resolve(window.SOK_DATA) : new Promise((ok, fel) => {
  const s = document.createElement('script');
  s.src = upp + 'sok-data.js' + SV; s.onload = () => ok(window.SOK_DATA); s.onerror = fel; document.head.append(s);
}).catch(() => fetch(upp + 'sok.json').then(r => r.json())));
for (const sok of document.querySelectorAll('input[data-sok]')) {
  const ut = sok.nextElementSibling, upp = sok.dataset.upp || '', drop = ut.classList.contains('sokdrop');
  const visa = (a) => { ut.hidden = !a; };
  let traffar = [], aktiv = -1;
  const rader = () => [...ut.querySelectorAll('li.traff')];
  const markera = n => {
    const r = rader();
    if (!r.length) { aktiv = -1; return; }
    aktiv = (n + r.length) % r.length;
    r.forEach((li, k) => { li.classList.toggle('vald', k === aktiv); li.setAttribute('aria-selected', k === aktiv); });
    r[aktiv].scrollIntoView({ block: 'nearest' });
  };
  const sok_ = () => {
    const q = norm(sok.value);
    ut.replaceChildren(); traffar = []; aktiv = -1;
    if (!q) { visa(false); return; }
    last(upp).then(idx => {
      if (q !== norm(sok.value)) return;
      traffar = idx.filter(p => p.nycklar.some(k => k.includes(q)));
      ut.replaceChildren();
      visa(true);
      if (!traffar.length) { const li = document.createElement('li'); li.textContent = 'Inga träffar.'; ut.append(li); return; }
      for (const p of traffar.slice(0, 30)) {
        const li = document.createElement('li'), a = document.createElement('a'), b = document.createElement('b');
        li.className = 'traff'; li.setAttribute('role', 'option');
        a.href = upp + p.url; b.textContent = p.titel; a.append(b);
        if (p.sv) a.append(' – ' + p.sv);
        li.append(a); ut.append(li);
      }
    });
  };
  ut.setAttribute('role', 'listbox');
  sok.addEventListener('input', sok_);
  sok.addEventListener('focus', () => { if (sok.value) sok_(); });
  sok.addEventListener('keydown', ev => {
    if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
      if (!rader().length) return;
      ev.preventDefault(); visa(true);
      markera(aktiv < 0 ? (ev.key === 'ArrowDown' ? 0 : -1) : aktiv + (ev.key === 'ArrowDown' ? 1 : -1));
    } else if (ev.key === 'Enter') {
      const r = rader();
      if (r.length) { ev.preventDefault(); location.href = r[aktiv >= 0 ? aktiv : 0].querySelector('a').href; }
    } else if (ev.key === 'Escape') { sok.value = ''; sok_(); sok.blur(); }
  });
  ut.addEventListener('mousemove', ev => { const li = ev.target.closest('li.traff'); if (li) markera(rader().indexOf(li)); });
  if (drop) document.addEventListener('click', ev => { if (!ev.target.closest('.sokbox')) visa(false); });
}
// Tangenten / hoppar till sökfältet (utom när man redan skriver någonstans).
document.addEventListener('keydown', ev => {
  if (ev.key !== '/' || ev.ctrlKey || ev.metaKey || ev.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) return;
  const s = document.querySelector('input[data-sok]');
  if (s) { ev.preventDefault(); s.focus(); }
});
