// Visa och dölj kommentarerna från Google Docs på råexportens sidor. Valet sparas i webbläsaren om det går.
(function () {
  var knapp = document.getElementById('kommentarsknapp');
  if (!knapp) return;
  var antal = document.querySelectorAll('blockquote.gd').length;
  function satt(dolj) {
    document.body.classList.toggle('dolj-kommentarer', dolj);
    knapp.setAttribute('aria-pressed', String(!dolj));
    knapp.textContent = (dolj ? 'Visa ' : 'Dölj ') + antal + ' kommentarer';
    try { localStorage.setItem('sdo-dolj-kommentarer', dolj ? '1' : '0'); } catch (e) {}
  }
  var sparat = '0';
  try { sparat = localStorage.getItem('sdo-dolj-kommentarer') || '0'; } catch (e) {}
  satt(sparat === '1');
  knapp.addEventListener('click', function () { satt(!document.body.classList.contains('dolj-kommentarer')); });
})();
// Knapp som växlar mellan mörkt och ljust läge. Valet sparas i webbläsaren (om den tillåter det).
(function () {
  var knapp = document.getElementById('temaknapp');
  if (!knapp) return;
  var rot = document.documentElement;
  function mörkt() {
    var t = rot.getAttribute('data-theme');
    if (t === 'dark') return true;
    if (t === 'light') return false;
    return !!(window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
  }
  function uppdatera() {
    var m = mörkt();
    knapp.textContent = m ? '☀\uFE0E' : '☾';   // bara en symbol: solen när man kan byta till ljust, månen när man kan byta till mörkt
    knapp.setAttribute('aria-label', m ? 'Byt till ljust läge' : 'Byt till mörkt läge');
    knapp.title = m ? 'Byt till ljust läge' : 'Byt till mörkt läge';
  }
  knapp.addEventListener('click', function () {
    var nytt = mörkt() ? 'light' : 'dark';
    rot.setAttribute('data-theme', nytt);
    try { localStorage.setItem('sdo-tema', nytt); } catch (e) {}
    uppdatera();
  });
  uppdatera();
})();
// Flikar i DPD-panelerna och betydelsevalet på ordsidor. Utan JavaScript visas allt efter varandra.
for (const panel of document.querySelectorAll('.dpd-panel')) {
  const knappar = [...panel.querySelectorAll('[role=tab]')], paneler = [...panel.querySelectorAll('[role=tabpanel]')];
  const visa = k => {
    for (const b of knappar) b.setAttribute('aria-selected', String(b === k));
    for (const p of paneler) p.hidden = p.dataset.flik !== k.dataset.flik;
  };
  knappar.forEach(k => k.addEventListener('click', () => visa(k)));
  knappar.forEach((k, i) => k.addEventListener('keydown', ev => {
    const d = ev.key === 'ArrowRight' ? 1 : ev.key === 'ArrowLeft' ? -1 : 0;
    if (d) { const n = knappar[(i + d + knappar.length) % knappar.length]; n.focus(); visa(n); }
  }));
  visa(knappar[0]);
}
const val = document.getElementById('valjare');
if (val) {
  const sek = [...document.querySelectorAll('section.betydelse')], lankar = [...val.querySelectorAll('a')];
  const valj = id => {
    const rad = sek.find(s => s.id === id) || sek[0];
    for (const s of sek) s.hidden = s !== rad;
    for (const a of lankar) a.parentElement.classList.toggle('vald', a.dataset.b === rad.id);
  };
  for (const a of lankar) a.addEventListener('click', ev => { ev.preventDefault(); history.replaceState(null, '', '#' + a.dataset.b); valj(a.dataset.b); });
  valj(location.hash.slice(1));
}
