"""Tester för SDO-ren 0.2. Kör: python3 -m unittest discover -s verktyg"""
import re
import sys
import tempfile
import unicodedata
import unittest
from html.parser import HTMLParser
from pathlib import Path

HAR = Path(__file__).resolve().parent
sys.path.insert(0, str(HAR))

import bygg  # noqa: E402
import validera  # noqa: E402
from sdo import ROT, normalisera  # noqa: E402


class Skanna(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.hrefs, self.srcs, self.dd, self._dd = [], [], [], [], False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a:
            self.ids.append(a['id'])
        if tag == 'a' and a.get('href'):
            self.hrefs.append(a['href'])
        if tag in ('link', 'script', 'img') and (a.get('href') or a.get('src')):
            self.srcs.append(a.get('href') or a.get('src'))
        if tag == 'dd' and a.get('class', '').startswith('n-'):
            self._dd = True
            self.dd.append('')

    def handle_endtag(self, tag):
        if tag == 'dd':
            self._dd = False

    def handle_data(self, d):
        if self._dd:
            self.dd[-1] += d


class Tester(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ut = Path(tempfile.mkdtemp())
        sys.argv = ['bygg.py', str(ROT / 'data'), str(cls.ut)]
        bygg.main()
        cls.poster, cls.fel, cls.varn = validera.validera()

    def sidor(self):
        return list(self.ut.glob('ord/*.html')) + list(self.ut.glob('kategorier/*.html'))

    def test_datan_validerar(self):
        self.assertEqual(self.fel, [])

    def test_en_sida_per_post(self):
        for i, p in self.poster.items():
            if p['fm']['avsnitt'] == 'Engelska':
                self.assertFalse((self.ut / 'ord' / f'{i}.html').exists(), i)
                continue
            mapp = 'kategorier' if p['fm']['typ'] == 'kategori' else 'ord'
            self.assertTrue((self.ut / mapp / f'{i}.html').exists(), i)
        self.assertEqual(len(self.sidor()), 175)   # utan de 26 engelska orden

    def test_lankar_och_filer_finns(self):
        for f in self.sidor() + [self.ut / 'index.html', self.ut / 'om.html']:
            s = Skanna()
            s.feed(f.read_text(encoding='utf-8'))
            for h in s.hrefs + s.srcs:
                if h.startswith(('http', 'mailto', '#')):
                    continue
                self.assertFalse(h.startswith('/'), f'{f.name}: {h}')
                mal = (f.parent / h.split('#')[0].split('?')[0]).resolve()
                self.assertTrue(mal.exists(), f'{f.name}: {h}')
            for h in s.hrefs:
                if h.startswith('#'):
                    self.assertIn(h[1:], s.ids, f'{f.name}: {h}')

    def test_inga_externa_resurser(self):
        for f in self.sidor() + [self.ut / 'index.html']:
            t = f.read_text(encoding='utf-8')
            self.assertNotIn('fonts.googleapis', t)
            self.assertFalse(re.search(r'<(script|link)[^>]+(src|href)="https?://', t))

    def test_ordsidor_visar_bara_tabellen(self):
        import html as h
        for i, p in self.poster.items():
            fm = p['fm']
            if fm['avsnitt'] == 'Engelska':
                continue
            t = (self.ut / ('kategorier' if fm['typ'] == 'kategori' else 'ord') / f'{i}.html').read_text(encoding='utf-8')
            self.assertNotIn('class="ny"', t)
            if fm['typ'] == 'ord':
                self.assertNotIn('Idéer', t, i)
                self.assertEqual(t.count('class="rad"'), len(fm['betydelser']), i)
                self.assertNotIn('<section class="betydelse"', t)
                self.assertNotIn('kommentarer-ord', t)
                text = h.unescape(re.sub(r'<[^>]+>', '', t)).replace('*', '')
                for b in fm['betydelser']:
                    for n in ('forsta', 'andra', 'experiment'):
                        if b.get('sv', {}).get(n):
                            for x in b['sv'][n]:
                                self.assertIn(x.replace('*', ''), text, f'{i}: {x}')
                            break

    def test_inget_engelskt_pa_sidorna(self):
        for f in self.sidor() + [self.ut / 'index.html']:
            t = f.read_text(encoding='utf-8')
            self.assertNotIn('lang="en"', t, f.name)
            self.assertNotIn('class="eng"', t, f.name)
            self.assertNotIn('<dt>Engelska</dt>', t, f.name)
        sati = (self.ut / 'ord' / 'sati.html').read_text(encoding='utf-8')
        self.assertNotIn('memory; remembering', sati)
        self.assertNotIn('Mindfulness', sati)

    def test_ordningar(self):
        poster = {i: p for i, p in self.poster.items() if p['fm']['avsnitt'] != 'Engelska'}
        o, ord_ = bygg.ordningar(poster)
        for namn, grupper in ord_.items():
            ids = [i for g in grupper for i in g['ids']]
            self.assertEqual(sorted(set(ids)), sorted(poster), namn)

    def test_kommentarer_kommer_med(self):
        n = sum(1 for p in self.poster.values() if '## Kommentarer' in p['body'] and p['fm']['typ'] == 'kategori')
        self.assertEqual(n, 9)   # bara kategorierna visar kommentarer; ordsidorna är minimala
        antal = sum(1 for f in self.sidor() if 'kommentarer-ord' in f.read_text(encoding='utf-8'))
        self.assertEqual(antal, n)

    def test_nfc_och_dpd_kalla(self):
        for f in self.sidor() + [self.ut / 'index.html', self.ut / 'om.html']:
            t = f.read_text(encoding='utf-8')
            self.assertEqual(unicodedata.normalize('NFC', t), t, f.name)
        t = (self.ut / 'ord' / 'sati.html').read_text(encoding='utf-8')
        self.assertIn('https://www.dpdict.net/?q=sati', t)
        self.assertIn('id 57615', t)
        self.assertIn('dpd.db v0.4.20261026', (self.ut / 'om.html').read_text(encoding='utf-8'))

    def test_normalisering(self):
        self.assertEqual(normalisera('Saṁsāra'), normalisera('saṃsāra'))
        self.assertEqual(normalisera('Luang por'), normalisera('luang-por'))

    def test_markdown_for_kommentarer(self):
        h = bygg.md('- **MB** (2025-07-05): hej\n\nmer text\n- **JD** (2025-07-05): svar\n\n> citat\n>\n> mer')
        self.assertIn('<strong>MB</strong>', h)
        self.assertEqual(h.count('<li>'), 2)
        self.assertNotIn('<script', bygg.md('<script>x</script>'))

    def test_diskussionsruta_pa_varje_ord_och_kategori(self):
        from urllib.parse import quote
        for f in self.sidor():
            t = f.read_text(encoding='utf-8')
            kat = f.parent.name == 'kategorier'
            nyckel = f'{"kategori" if kat else "ord"}:{f.stem}'
            self.assertEqual(t.count('id="diskussion"'), 1, f.name)
            self.assertIn(f'data-nyckel="{nyckel}"', t, f.name)
            self.assertIn(f'data-sida="{bygg.SAJT}{f.parent.name}/{f.name}"', t, f.name)
            self.assertIn(f'https://github.com/{bygg.DISK_REPO}/discussions/new?category={bygg.DISK_KATEGORI}', t, f.name)
            self.assertIn(quote(f'({nyckel})'), t, f.name)     # nyckeln står sist i titeln
            self.assertIn('diskussion.js?v=', t, f.name)
        text = 'Diskussionen är för dem som är inbjudna, och man loggar in med sitt GitHub-konto. Ingen behöver svara. Sidan ändrar inga ord eller förslag. '
        for f in self.sidor():
            h = f.read_text(encoding='utf-8')
            self.assertIn(text + '<a href="../diskussion.html">Klicka här för att få reda på hur du gör för att bli inbjuden och själv kunna kommentera.</a>', h, f.name)
        # startsidan och Om-sidan har ingen ruta
        for namn in ('index.html', 'om.html'):
            self.assertNotIn('id="diskussion"', (self.ut / namn).read_text(encoding='utf-8'))

    def test_diskussionsadresser_samlade_pa_ett_stalle(self):
        # adresserna får bara stå i bygg.py (konstanterna) och i data-attributen, inte i andra skript
        for f in (ROT / 'statiskt').glob('*.js'):
            t = f.read_text(encoding='utf-8')
            self.assertNotIn('workers.dev', t, f.name)
            self.assertNotIn('1-privat', t, f.name)
        self.assertTrue(bygg.SAJT.endswith('/'))

    def test_inbjudningssidan(self):
        h = (self.ut / 'diskussion.html').read_text(encoding='utf-8')
        self.assertIn('Så blir du inbjuden', h)
        for ord_ in ('jayadhamma', 'Jayadhamma', 'Mantano', 'gmail', '@'):
            self.assertNotIn(ord_, h)        # inga namn eller kontaktuppgifter på den publika sidan

    def test_diskussionen_ar_sakert_skriven(self):
        js = (ROT / 'statiskt' / 'diskussion.js').read_text(encoding='utf-8')
        self.assertNotIn('innerHTML', js)       # text från GitHub sätts bara med textContent
        self.assertNotIn('document.write', js)
        self.assertNotIn('eval(', js)
        # inget skickas innan man loggar in: ingen fetch före ladda()
        self.assertIn("if (!hamta()) return visaInloggning();", js)

    def test_inga_personuppgifter_i_diskussionslankarna(self):
        for f in self.sidor():
            t = f.read_text(encoding='utf-8')
            ruta = t[t.index('<section class="diskussion"'):t.index('</section>', t.index('<section class="diskussion"'))]
            for ord_ in ('jayadhamma', 'Jayadhamma', 'gmail', 'noreply', '@'):
                self.assertNotIn(ord_, ruta, f'{f.name}: {ord_}')

    def test_ingen_redigering_eller_issue_pa_sidan(self):
        for f in self.sidor() + [self.ut / 'index.html', self.ut / 'om.html', self.ut / 'diskussion.html']:
            t = f.read_text(encoding='utf-8')
            self.assertNotIn('issues/new', t, f.name)
            self.assertNotIn('Gör en issue', t, f.name)
            self.assertNotIn('Redigera', t, f.name)

    def test_version(self):
        self.assertEqual(bygg.VERSION, '0.2')
        self.assertIn('SDO-ren 0.2', (self.ut / 'om.html').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
