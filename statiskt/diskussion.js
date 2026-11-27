// Diskussionsrutan längst ned på ord- och kategorisidor (SDO-ren 0.2).
// Rutan läser och skriver inlägg i GitHub Discussions åt den som loggat in med sitt eget GitHub-konto.
// Den ändrar ingen data på sidan. Ingenting skickas till någon tjänst förrän man själv loggar in.
// All text från GitHub sätts med textContent, aldrig som HTML.
(function () {
  var rot = document.getElementById('diskussion');
  if (!rot) return;
  var app = rot.querySelector('.disk-app');
  var W = rot.dataset.worker;
  var REPO = rot.dataset.repo;
  var NYCKEL = rot.dataset.nyckel;
  var TITEL = rot.dataset.titel;
  var SIDA = rot.dataset.sida;
  var TOKEN = 'sdo_disk_token';
  var vad = NYCKEL.indexOf('kategori:') === 0 ? 'den här kategorin' : 'det här ordet';

  function hamta() { try { return sessionStorage.getItem(TOKEN); } catch (e) { return null; } }
  function spara(t) { try { sessionStorage.setItem(TOKEN, t); } catch (e) {} }
  function rensa() { try { sessionStorage.removeItem(TOKEN); } catch (e) {} }

  // Efter inloggningen kommer man tillbaka hit med #token=… i adressen. Den tas bort direkt.
  (function () {
    if (location.hash.indexOf('#token=') !== 0) return;
    var p = new URLSearchParams(location.hash.slice(1));
    try { history.replaceState(null, '', location.pathname + location.search + '#diskussion'); } catch (e) {}
    if (p.get('token') && p.get('repo') === REPO) spara(p.get('token'));
  })();

  function el(tag, klass, text) {
    var x = document.createElement(tag);
    if (klass) x.className = klass;
    if (text !== undefined) x.textContent = text;
    return x;
  }
  function knapp(text, klick, klass) {
    var b = el('button', klass || '', text);
    b.type = 'button';
    b.addEventListener('click', klick);
    return b;
  }
  function tom() { while (app.firstChild) app.removeChild(app.firstChild); }
  function datum(iso) { try { return new Date(iso).toLocaleDateString('sv-SE'); } catch (e) { return ''; } }

  function api(sokvag, tillval) {
    tillval = tillval || {};
    var headers = { Authorization: 'Bearer ' + hamta() };
    if (tillval.body) headers['Content-Type'] = 'application/json';
    return fetch(W + sokvag, { method: tillval.method || 'GET', headers: headers, body: tillval.body ? JSON.stringify(tillval.body) : undefined })
      .then(function (svar) {
        return svar.json().catch(function () { return {}; }).then(function (data) {
          if (svar.status === 401) { rensa(); var f = new Error('401'); f.inloggning = true; throw f; }
          if (!svar.ok || data.error || (data.errors && data.errors.length)) {
            var m = data.error || (data.errors && data.errors[0] && data.errors[0].message) || ('HTTP ' + svar.status);
            var fel = new Error(m); fel.status = svar.status; throw fel;
          }
          return data;
        });
      });
  }

  function loggaIn() {
    location.href = W + '/login?repo=' + encodeURIComponent(REPO) + '&return=' + encodeURIComponent(location.origin + location.pathname);
  }

  function visaInloggning(meddelande) {
    tom();
    app.appendChild(el('p', 'disk-info', meddelande || 'Logga in med GitHub för att läsa och skriva i diskussionen om ' + vad + '.'));
    app.appendChild(knapp('Logga in med GitHub', loggaIn, 'disk-primar'));
  }

  function visaFel(fel) {
    tom();
    var tillgang = fel.status === 403 || fel.status === 404 || /Could not resolve|NOT_FOUND|inbjud|Resource not accessible/i.test(fel.message);
    app.appendChild(el('p', 'disk-fel', tillgang
      ? 'Du har inte tillgång till diskussionen med det här kontot. Den är bara för dem som är inbjudna.'
      : 'Det gick inte att hämta diskussionen just nu (' + fel.message + '). Försök igen om en stund.'));
    var rad = el('p', 'disk-rad');
    rad.appendChild(knapp('Försök igen', ladda));
    rad.appendChild(knapp('Logga ut', loggaUt));
    app.appendChild(rad);
  }

  function loggaUt() { rensa(); visaInloggning(); }

  function skrivformular(etikett, knapptext, skicka, avbryt) {
    var f = el('form', 'disk-form');
    var l = el('label', '', etikett);
    var ta = el('textarea');
    ta.required = true; ta.rows = 4; ta.maxLength = 10000;
    l.appendChild(ta);
    var s = el('button', 'disk-primar', knapptext); s.type = 'submit';
    var st = el('span', 'disk-status'); st.setAttribute('role', 'status');
    f.appendChild(l); f.appendChild(s);
    if (avbryt) f.appendChild(knapp('Avbryt', avbryt));
    f.appendChild(st);
    f.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var text = ta.value.trim();
      if (!text) return;
      s.disabled = true; st.textContent = 'Skickar…'; st.className = 'disk-status';
      skicka(text).then(ladda, function (fel) {
        if (fel.inloggning) return visaInloggning('Inloggningen gäller inte längre. Logga in igen.');
        s.disabled = false; st.textContent = 'Det gick inte att skicka: ' + fel.message; st.className = 'disk-status disk-fel';
      });
    });
    return f;
  }

  // Trådens första text börjar med två rader som sidan själv skrev ("Diskussion om …", "Sida: …"). De döljs här.
  function utanIntro(text) {
    var delar = String(text || '').split('\n');
    if (delar[0] && delar[0].indexOf('Diskussion om ') === 0) {
      var i = 1;
      if (delar[i] && delar[i].indexOf('Sida: ') === 0) i++;
      while (delar[i] !== undefined && delar[i].trim() === '') i++;
      return delar.slice(i).join('\n');
    }
    return text;
  }

  function inlagg(forfattare, tid, text, extra) {
    var d = el('div', 'disk-inlagg');
    var m = el('p', 'disk-meta');
    m.appendChild(el('strong', '', forfattare || 'okänd'));
    m.appendChild(document.createTextNode(' · ' + datum(tid)));
    d.appendChild(m);
    d.appendChild(el('p', 'disk-text', text));
    if (extra) d.appendChild(extra);
    return d;
  }

  function visaTrad(d, login) {
    tom();
    var topp = el('p', 'disk-rad');
    topp.appendChild(document.createTextNode(login ? 'Inloggad som ' + login + '. ' : ''));
    topp.appendChild(knapp('Logga ut', loggaUt));
    app.appendChild(topp);
    var a = el('a', '', 'Öppna tråden på GitHub');
    a.href = d.url; a.rel = 'noopener';
    var l = el('p', 'disk-info'); l.appendChild(a);
    app.appendChild(l);
    if (d.locked) app.appendChild(el('p', 'disk-info', 'Tråden är låst. Du kan läsa den men inte svara här.'));

    app.appendChild(inlagg(d.author && d.author.login, d.createdAt, utanIntro(d.bodyText)));

    var lista = el('div', 'disk-kommentarer');
    var noder = (d.comments && d.comments.nodes) || [];
    var svarsruta = el('div', 'disk-svarsruta');
    noder.forEach(function (k) {
      var knappar = null;
      if (!d.locked && !k.deletedAt) {
        knappar = el('p', 'disk-rad');
        knappar.appendChild(knapp('Svara', function () { visaSvarsformular(svarsruta, k, d.number); }));
      }
      var ruta = inlagg(k.author && k.author.login, k.createdAt, k.deletedAt ? '(borttaget)' : k.bodyText, knappar);
      var svar = (k.replies && k.replies.nodes) || [];
      if (svar.length) {
        var sub = el('div', 'disk-svar');
        svar.forEach(function (s) { sub.appendChild(inlagg(s.author && s.author.login, s.createdAt, s.deletedAt ? '(borttaget)' : s.bodyText)); });
        ruta.appendChild(sub);
      }
      lista.appendChild(ruta);
    });
    app.appendChild(lista);
    app.appendChild(svarsruta);

    if (!d.locked) {
      app.appendChild(skrivformular('Skriv ett svar', 'Skicka', function (text) {
        return api('/discussions/' + d.number + '/comments?repo=' + encodeURIComponent(REPO), { method: 'POST', body: { body: text } });
      }));
    }
  }

  function visaSvarsformular(plats, kommentar, nummer) {
    while (plats.firstChild) plats.removeChild(plats.firstChild);
    plats.appendChild(el('p', 'disk-info', 'Svarar ' + (kommentar.author ? kommentar.author.login : 'på kommentaren') + ':'));
    plats.appendChild(skrivformular('Ditt svar', 'Skicka svar', function (text) {
      return api('/discussions/' + nummer + '/comments?repo=' + encodeURIComponent(REPO), { method: 'POST', body: { body: text, replyToId: kommentar.id } });
    }, function () { while (plats.firstChild) plats.removeChild(plats.firstChild); }));
    plats.scrollIntoView({ block: 'nearest' });
  }

  function visaIngenTrad(login) {
    tom();
    var topp = el('p', 'disk-rad');
    topp.appendChild(document.createTextNode(login ? 'Inloggad som ' + login + '. ' : ''));
    topp.appendChild(knapp('Logga ut', loggaUt));
    app.appendChild(topp);
    app.appendChild(el('p', 'disk-info', 'Ingen har pratat om ' + vad + ' här än. Det går bra att låta bli, och det går bra att börja.'));
    app.appendChild(skrivformular('Ditt inlägg', 'Starta diskussionen', function (text) {
      return api('/thread?repo=' + encodeURIComponent(REPO), { method: 'POST', body: { key: NYCKEL, titel: TITEL, url: SIDA, body: text } });
    }));
  }

  var inloggadSom = null;
  function ladda() {
    if (!hamta()) return visaInloggning();
    app.appendChild(el('p', 'disk-info', 'Hämtar…'));
    var anvandare = inloggadSom ? Promise.resolve(inloggadSom) :
      fetch('https://api.github.com/user', { headers: { Authorization: 'Bearer ' + hamta() } })
        .then(function (r) { return r.ok ? r.json() : {}; }).then(function (u) { return (inloggadSom = u.login || ''); }, function () { return ''; });
    Promise.all([api('/thread?repo=' + encodeURIComponent(REPO) + '&key=' + encodeURIComponent(NYCKEL)), anvandare])
      .then(function (r) {
        var d = r[0].data && r[0].data.repository && r[0].data.repository.discussion;
        if (d) visaTrad(d, r[1]); else visaIngenTrad(r[1]);
      })
      .catch(function (fel) {
        if (fel.inloggning) return visaInloggning('Inloggningen gäller inte längre. Logga in igen.');
        visaFel(fel);
      });
  }

  ladda();
  if (location.hash === '#diskussion') rot.scrollIntoView();
})();
