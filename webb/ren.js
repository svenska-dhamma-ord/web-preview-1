// Sortering på startsidan. Utan JavaScript visas den alfabetiska listan.
(function () {
  var knappar = document.querySelectorAll('.sortknappar button');
  var sektioner = document.querySelectorAll('section.sortering');
  var namn = document.getElementById('sortnamn');
  if (!knappar.length) return;
  function visa(s, spara) {
    var fanns = false;
    knappar.forEach(function (k) {
      var pa = k.dataset.sortering === s;
      k.setAttribute('aria-pressed', pa);
      if (pa) { fanns = true; namn.textContent = ': ' + k.textContent; }
    });
    if (!fanns) return visa('alfabet', spara);
    sektioner.forEach(function (x) { x.hidden = x.dataset.sortering !== s; });
    if (spara) {
      try { history.replaceState(null, '', s === 'alfabet' ? location.pathname : '?sortera=' + s); } catch (e) {}
    }
  }
  knappar.forEach(function (k) { k.addEventListener('click', function () { visa(k.dataset.sortering, true); }); });
  visa(new URLSearchParams(location.search).get('sortera') || 'alfabet', false);
})();
