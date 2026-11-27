#!/usr/bin/env python3
"""Bygg SDO-ren 0.2 till en statisk webbplats i webb/, i SDO-prototypens gamla design.

    python3 verktyg/bygg.py [datamapp] [utmapp]

Inga beroenden utöver PyYAML. Startsida med sortering, en sida per ord (ord/<id>.html) och per kategori
(kategorier/<id>.html), och Om-sidan. Relativa sökvägar, så sidan fungerar på GitHub Pages och från en
vanlig webbserver. Utseendet (stil.css, panel.css, typsnitt, logotyp) är prototypens.

Fältet `nya` i datan visas inte: Claudes förslag har samma status som gruppens (beslut av Jayadhamma).

Version 0.2 lägger till en diskussionsruta längst ned på varje ord- och kategorisida (se `diskussionsruta`).
Rutan ändrar ingen data. Allt som kan behöva bytas (sidans adress, diskussionsrepot) står under "Diskussion" nedan.
"""
import hashlib
import html
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path
from urllib.parse import quote

from sdo import ROT, las_alla, normalisera

e = html.escape
VERSION = (ROT / 'version.txt').read_text(encoding='utf-8').strip()
DATUM = '27 november 2026'
REPO = 'svenska-dhamma-ord/web-preview-1'

# ---- Diskussion (0.2). Det här är den enda platsen där adresserna står.
SAJT = 'https://svenska-dhamma-ord.github.io/web-preview-1/'   # sidans adress; diskussionslänkarna är absoluta
DISK_WORKER = 'https://sdo-diskussioner.svenska-dhamma-ord.workers.dev'   # läser och skriver diskussionerna åt den inloggade
DISK_REPO = 'svenska-dhamma-ord/1-privat'   # repot där trådarna ligger (privat: bara inbjudna ser dem)
DISK_KATEGORI = 'kategori-2'   # kategorins slug i förifyllda länkar; Workerns ORD_KATEGORI ska vara samma kategori

SPRAK = {'pi': 'Pali', 'sa': 'Sanskrit', 'en': 'Engelska', 'th': 'Thailändska', 'si': 'Singalesiska'}
SPRAKORDNING = ['pi', 'sa', 'en', 'th', 'si']
HUVUDSPRAK = {'Del I': 'pi', 'Pali': 'pi', 'Sanskrit': 'sa', 'Engelska': 'en', 'Thailändska': 'th', 'Singalesiska': 'si'}
SPRAKTEXT = {'pi': 'pali', 'sa': 'sanskrit', 'en': 'engelska', 'th': 'thailändska', 'si': 'singalesiska'}
AVSNITT_ORDNING = ['Pali', 'Sanskrit', 'Thailändska', 'Singalesiska']
AVSNITT_NAMN = {'Pali': 'Vokabulär: Pali', 'Sanskrit': 'Vokabulär: Sanskrit',
                'Thailändska': 'Vokabulär: Thailändska', 'Singalesiska': 'Vokabulär: Singalesiska'}
KATEGORIORDNING = ['tiratana', 'tipitaka', 'tilakkhana', 'cattari-ariyasaccani', 'ariyatthangikamagga', 'mula-kilesa',
                   'tanha', 'asava', 'brahmavihara', 'khandha', 'bojjhanga', 'paticcasamuppada', 'satipatthana',
                   'nivarana', 'indriya']   # som i arbetsdokumentet
NIVAER = [('forsta', 'Förstahandsval', 'n-forsta'), ('andra', 'Andrahandsval', 'n-andra'),
          ('experiment', 'Idéer', 'n-ideer'), ('avvisade', 'Avvisade', 'n-ideer')]
NIVAGRUPPER = [(1, 'Har förstahandsval'), (2, 'Har andrahandsval men inget förstahandsval'),
               (3, 'Har bara idéer'), (4, 'Förslag som inte är nivåindelade (vokabulären)'), (5, 'Inga förslag')]
SORTERINGAR = [('alfabet', 'Alfabet'), ('kategori', 'Kategori och avsnitt'), ('niva', 'Nivå'), ('pali', 'Pali-ord')]
ENGELSKA_ETIKETTER = {'Mindfulness'}   # sidan är svensk: etiketter på engelska visas inte, förslagen får vara rubrik
def logo(klass):
    """Den vanliga logotypen som inline-SVG med currentColor, som i prototypen: följer textfärgen i ljust och mörkt läge."""
    t = (ROT / 'logotyp' / 'logotyp.svg').read_text(encoding='utf-8')
    inre = t[t.index('<g '):t.rindex('</svg>')]
    return (f'<svg class="{klass}" xmlns="http://www.w3.org/2000/svg" viewBox="144 225 3811 3811" '
            f'aria-hidden="true" focusable="false">{inre}</svg>')


DPD_URL = 'https://www.dpdict.net/?q='


# ---------------------------------------------------------------- inläsning och ordning

def las(data):
    poster, problem = las_alla(data)
    if problem:
        raise SystemExit('Kan inte läsa datan:\n' + '\n'.join(problem))
    dpd = json.loads((ROT / 'extern' / 'dpd' / 'dpd-urval.json').read_text(encoding='utf-8'))
    return poster, dpd


def huvudform(fm):
    for s in [HUVUDSPRAK[fm['avsnitt']]] + SPRAKORDNING:
        if fm['former'].get(s):
            return fm['former'][s][0]
    raise ValueError(fm['id'])


def niva_av(fm):
    """1–5, se NIVAGRUPPER. Alla förslag räknas lika, också de som står i `nya`."""
    har = set()
    for b in (fm['betydelser'] if fm['typ'] == 'ord' else [fm]):
        for n in ('forsta', 'andra', 'experiment'):
            if b.get('sv', {}).get(n):
                har.add(n)
    if 'forsta' in har and not fm.get('nivaindelat', True):
        return 4
    for nr, n in ((1, 'forsta'), (2, 'andra'), (3, 'experiment')):
        if n in har:
            return nr
    return 5


def bokstav(nyckel):
    return nyckel[:1].upper() if nyckel and nyckel[0].isalpha() else '#'


def gruppera(ids, nyckel_fn, prefix):
    grupper, senast = [], None
    for i in ids:
        b = nyckel_fn(i)
        if b != senast:
            grupper.append({'id': f'{prefix}-' + (b.lower() if b != '#' else 'ovriga'), 'rubrik': b, 'ids': []})
            senast = b
        grupper[-1]['ids'].append(i)
    return grupper


def ordningar(poster):
    o = {}
    for i, p in poster.items():
        fm = p['fm']
        o[i] = {'huvud': huvudform(fm), 'alfa': normalisera(huvudform(fm)),
                'pali': normalisera(fm['former']['pi'][0]) if fm['former'].get('pi') else '', 'niva': niva_av(fm)}
    alfa = sorted(poster, key=lambda i: (o[i]['alfa'], i))
    med_pali = sorted((i for i in poster if o[i]['pali']), key=lambda i: (o[i]['pali'], o[i]['alfa'], i))
    utan = [i for i in alfa if not o[i]['pali']]
    pali = gruppera(med_pali, lambda i: bokstav(o[i]['pali']), 'pali')
    if utan:
        pali.append({'id': 'pali-utan', 'rubrik': 'Utan pali-form', 'ids': utan})
    niva = [{'id': f'niva-{n}', 'rubrik': r, 'ids': [i for i in alfa if o[i]['niva'] == n]} for n, r in NIVAGRUPPER]
    niva = [g for g in niva if g['ids']]
    kategori, visad = [], set()
    for k in KATEGORIORDNING:
        ids = [k] + [m if isinstance(m, str) else m['id'] for m in poster[k]['fm']['medlemmar']]
        kategori.append({'id': 'kategori-' + k, 'rubrik': o[k]['huvud'], 'kategori': k, 'ids': ids})
        visad.update(ids)
    for a in AVSNITT_ORDNING + ['Del I']:
        ids = [i for i in alfa if poster[i]['fm']['avsnitt'] == a and i not in visad and poster[i]['fm']['typ'] == 'ord']
        if ids:
            kategori.append({'id': 'avsnitt-' + a.lower(), 'rubrik': AVSNITT_NAMN.get(a, 'Övriga ord i Del I'), 'ids': ids})
            visad.update(ids)
    saknas = set(poster) - visad
    if saknas:
        raise SystemExit(f'Poster som inte hamnade i kategori-sorteringen: {sorted(saknas)}')
    return o, {'alfabet': gruppera(alfa, lambda i: bokstav(o[i]['alfa']), 'alfabet'), 'kategori': kategori,
               'niva': niva, 'pali': pali}


# ---------------------------------------------------------------- text

def inline(t, rubriker=None):
    """Den lilla delmängd av Markdown som kommentarerna använder."""
    t = e(t, quote=False)
    if rubriker:
        t = re.sub(r'\[\[([a-z0-9-]+)\]\]',
                   lambda m: f'<a href="../{"kategorier" if poster_global.get(m.group(1), {}).get("fm", {}).get("typ") == "kategori" else "ord"}/{m.group(1)}.html">{e(rubriker.get(m.group(1), m.group(1)))}</a>', t)
    t = re.sub(r'`([^`]+)`', r'<code>\1</code>', t)
    t = re.sub(r'\[([^\]]+)\]\((https?://[^)\s]+)\)', lambda m: f'<a href="{m.group(2)}" rel="noopener">{m.group(1)}</a>', t)
    t = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])', r'<em>\1</em>', t)
    return t


def md(text, rubriker=None):
    return _block(text.split('\n'), rubriker)


def _block(lines, rubriker):
    ut, i, n = [], 0, len(lines)
    while i < n:
        rad = lines[i]
        if not rad.strip():
            i += 1
            continue
        if re.match(r'^#{1,6}\s', rad):
            niva = len(rad) - len(rad.lstrip('#'))
            ut.append(f'<h{min(niva + 3, 6)}>{inline(rad.lstrip("# ").strip(), rubriker)}</h{min(niva + 3, 6)}>')
            i += 1
            continue
        if rad.lstrip().startswith('>'):
            q = []
            while i < n and lines[i].lstrip().startswith('>'):
                q.append(re.sub(r'^\s*> ?', '', lines[i]))
                i += 1
            ut.append('<blockquote>' + _block(q, rubriker) + '</blockquote>')
            continue
        m = re.match(r'^([-*])\s+(.*)$', rad)
        if m:
            # punktlista: ett inlägg fortsätter tills nästa punkt, även efter tomma rader (så skrevs kommentarerna)
            poster = []
            while i < n and re.match(r'^([-*])\s+', lines[i]):
                post = [re.sub(r'^[-*]\s+', '', lines[i])]
                i += 1
                while i < n and not re.match(r'^([-*])\s+', lines[i]) and not re.match(r'^#{1,6}\s', lines[i]):
                    post.append(re.sub(r'^ {1,4}', '', lines[i]))
                    i += 1
                poster.append(post)
            ut.append('<ul>' + ''.join(f'<li>{_block(p, rubriker)}</li>' for p in poster) + '</ul>')
            continue
        m = re.match(r'^(\d+)\.\s+(.*)$', rad)
        if m:
            poster = []
            while i < n and re.match(r'^\d+\.\s+', lines[i]):
                post = [re.sub(r'^\d+\.\s+', '', lines[i])]
                i += 1
                while i < n and lines[i].strip() and not re.match(r'^\d+\.\s+', lines[i]) and lines[i].startswith(' '):
                    post.append(lines[i].strip())
                    i += 1
                poster.append(post)
                while i < n and not lines[i].strip() and i + 1 < n and re.match(r'^\d+\.\s+', lines[i + 1]):
                    i += 1
            ut.append('<ol>' + ''.join(f'<li>{_block(p, rubriker)}</li>' for p in poster) + '</ol>')
            continue
        para = []
        while i < n and lines[i].strip() and not lines[i].lstrip().startswith('>') \
                and not re.match(r'^([-*]|\d+\.)\s+', lines[i]) and not re.match(r'^#{1,6}\s', lines[i]):
            para.append(lines[i].rstrip('\n'))
            i += 1
        text = '\n'.join(para)
        text = re.sub(r' {2,}\n', '\x00', text)
        ut.append('<p>' + inline(text.replace('\n', ' '), rubriker).replace('\x00', '<br>') + '</p>')
    return ''.join(ut)


# ---------------------------------------------------------------- HTML

def kursiv(x):
    """Förslag kan ha *kursiv* text (pali-ord i en förklaring). Ett ensamt * lämnas som det är."""
    return re.sub(r'(?<![*\w])\*([^*\s][^*]*?)\*(?![*\w])', r'<em>\1</em>', e(x))


def forsta_nivan(b):
    """Förslagen på den högsta nivån som finns: förstahandsval, annars andrahandsval, annars idéer."""
    for n in ('forsta', 'andra', 'experiment'):
        if b.get('sv', {}).get(n):
            return b['sv'][n]
    return []


def kursiv_lista(items):
    return ', '.join(kursiv(x) for x in items)


def forslagstext(items):
    return ', '.join(kursiv(x) for x in items)


def kort_sv(fm, antal=3):
    """Det som står efter ordet i listorna: förstahandsval, annars andrahandsval, annars idéer."""
    bets = fm['betydelser'] if fm['typ'] == 'ord' else [fm]
    for n in ('forsta', 'andra', 'experiment'):
        items = []
        for b in bets:
            for x in b.get('sv', {}).get(n, []):
                if x not in items:
                    items.append(x)
        if items:
            text = ', '.join(items[:antal])
            return text if len(text) < 110 else text[:107].rsplit(' ', 1)[0] + '…'
    return ''


def dpd_lank(lemma):
    return DPD_URL + quote(re.sub(r'\s+\d+(\.\d+)*$', '', lemma))


def glossor(b, dpd):
    ut = []
    for d in b['dpd']:
        r = dpd['poster'][str(d)]
        g = r.get('meaning_1') or r.get('meaning_2') or ''
        if g and g not in ut:
            ut.append(g)
    return ut


def sv_dl(b, nivaindelat=True):
    rader, avv = [], []
    for n, namn, klass in NIVAER:
        items = b.get('sv', {}).get(n, [])
        if not items:
            continue
        if n == 'avvisade':
            avv = items
            continue
        if n == 'forsta' and not nivaindelat:
            namn = 'Förslag'
        rader.append(f'<dt class="{klass}">{namn}</dt><dd class="{klass}">{forslagstext(items)}</dd>')
    ut = f'<dl class="sv sv-a">{"".join(rader)}</dl>' if rader else ''
    if avv:
        ut += f'<details class="avvisade"><summary>Visa avvisade ({len(avv)})</summary><p>{forslagstext(avv)}</p></details>'
    return ut


def formlista(fm):
    dl = ''
    for s in SPRAKORDNING:
        if s == 'en':
            continue        # sidan är svensk: inga engelska former
        if fm['former'].get(s):
            dl += f'<dt>{SPRAK[s]}</dt><dd lang="{s}">{e(", ".join(fm["former"][s]))}</dd>'
    return f'<dl class="former">{dl}</dl>'


def suttalank(s):
    if s.get('uid'):
        url = 'https://suttacentral.net/' + s['uid'] + (f'/en/{s["oversattare"]}' if s.get('oversattare') else '')
        m = re.match(r'^([a-z]+)(.*)$', s['uid'])
        return f'<li>{e(s["namn"])} <a href="{e(url)}" rel="noopener">{e(m.group(1).upper() + " " + m.group(2))}</a></li>'
    return f'<li><a href="{e(s["url"])}" rel="noopener">{e(s["namn"])}</a></li>'


def kommentarer(body, rubriker):
    if '## Kommentarer' not in body:
        return ''
    text = body.split('## Kommentarer', 1)[1].strip()
    return f'<h2>Kommentarer</h2><div class="kommentarer-ord">{md(text, rubriker)}</div>'


def sida(titel, brod, upp='', beskrivning='', extra_js=()):
    js = ''.join(f'<script src="{upp}{f}?v=@@{f}@@"></script>' for f in extra_js)
    return f'''<!doctype html>
<html lang="sv"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light dark">
<title>{e(titel)}</title>
<meta name="description" content="{e(beskrivning)}">
<link rel="stylesheet" href="{upp}stil.css?v=@@stil.css@@"><link rel="stylesheet" href="{upp}panel.css?v=@@panel.css@@"><link rel="stylesheet" href="{upp}ren.css?v=@@ren.css@@">
<link rel="icon" href="{upp}ikon/favicon.svg" type="image/svg+xml"><link rel="icon" href="{upp}ikon/favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="{upp}ikon/apple-touch-icon.png">
<script>try{{var t=localStorage.getItem('sdo-tema');if(t==='dark'||t==='light')document.documentElement.setAttribute('data-theme',t)}}catch(e){{}}</script></head>
<body><script>document.documentElement.classList.add('js')</script>
<header class="topp"><div class="innre"><a class="marke" href="{upp}index.html">{logo("hornlogo")}<span>Hem</span></a><div class="sokbox"><input type="search" class="sokhuvud" data-sok data-upp="{upp}" placeholder="Sök ord" aria-label="Sök ord" autocomplete="off"><ul class="sokdrop" aria-live="polite" hidden></ul></div><nav><a href="{upp}om.html">Om SDO</a><button type="button" class="temaknapp" id="temaknapp" aria-label="Byt läge" title="Byt läge">☾</button></nav></div></header>
<main class="innre">{brod}</main>
<footer class="innre"><p>SDO-ren {e(VERSION)} · {DATUM}</p></footer>
<script src="{upp}panel.js?v=@@panel.js@@"></script><script src="{upp}sok.js?v=@@sok.js@@"></script>{js}
</body></html>
'''


def diskussionsruta(mapp, i, titel, kat):
    """Rutan längst ned på en ord- eller kategorisida. Utan JavaScript (eller utan inloggning) finns två vanliga länkar
    till GitHub. Titeln på tråden slutar med nyckeln `(ord:<id>)`, så att tråden hittas oavsett var den startades."""
    nyckel = f'{"kategori" if kat else "ord"}:{i}'
    sida = f'{SAJT}{mapp}/{i}.html'
    vad = 'den här kategorin' if kat else 'det här ordet'
    intro = f'Diskussion om {"kategorin" if kat else "ordet"} "{titel}".\nSida: {sida}\n\n'
    ny = (f'https://github.com/{DISK_REPO}/discussions/new?category={DISK_KATEGORI}'
          f'&title={quote(f"{titel} ({nyckel})")}&body={quote(intro)}')
    sok = f'https://github.com/{DISK_REPO}/discussions?discussions_q={quote(chr(34) + nyckel + chr(34))}'
    return (f'<section class="diskussion" id="diskussion" data-nyckel="{e(nyckel)}" data-titel="{e(titel)}" '
            f'data-sida="{e(sida)}" data-worker="{e(DISK_WORKER)}" data-repo="{e(DISK_REPO.split("/")[1])}">'
            f'<h2>Diskussion</h2>'
            f'<div class="disk-app" aria-live="polite"></div>'
            f'<p class="disk-lankar"><a href="{e(ny)}" rel="noopener">Diskutera {vad} på GitHub</a> · '
            f'<a href="{e(sok)}" rel="noopener">Se tidigare diskussion på GitHub</a></p>'
            f'<p class="disk-not">Diskussionen är för dem som är inbjudna, och man loggar in med sitt GitHub-konto. '
            f'Ingen behöver svara. Sidan ändrar inga ord eller förslag. '
            f'<a href="../diskussion.html">Klicka här för att få reda på hur du gör för att bli inbjuden och själv kunna kommentera.</a></p></section>')


def ordsida(i, p, o, dpd, rubriker):
    fm, body = p['fm'], p['body']
    kat = fm['typ'] == 'kategori'
    brod = ['<li><a href="../index.html">Hem</a></li>']
    if kat:
        brod.append('<li><a href="../index.html?sortera=kategori">Kategori</a></li>')
    elif fm.get('kategorier'):
        k = fm['kategorier'][0]
        brod.append(f'<li><a href="../kategorier/{k}.html">{e(rubriker[k])}</a></li>')
    else:
        brod.append(f'<li><a href="../index.html?sortera=kategori">{e(AVSNITT_NAMN.get(fm["avsnitt"], "Del I"))}</a></li>')
    brod.append(f'<li aria-current="page">{e(o["huvud"])}</li>')
    ut = [f'<div class="proto"><nav class="brod" aria-label="Var du är"><ol>{"".join(brod)}</ol></nav>',
          f'<h1 id="{i}"><span lang="{HUVUDSPRAK[fm["avsnitt"]]}">{e(o["huvud"])}</span></h1>', formlista(fm)]
    if kat:
        ut.append('<h2>Svenska förslag</h2>' + sv_dl(fm))
        medl = []
        for m in fm['medlemmar']:
            mid = m if isinstance(m, str) else m['id']
            mapp = 'kategorier' if poster_global[mid]['fm']['typ'] == 'kategori' else 'ord'
            text = f'<a href="../{mapp}/{mid}.html"><span lang="pi">{e(o_global[mid]["huvud"])}</span></a>'
            if not isinstance(m, str) and m.get('betydelse'):
                bet = next(b for b in poster_global[mid]['fm']['betydelser'] if b['id'] == m['betydelse'])
                text = text.replace('.html">', f'.html#b-{m["betydelse"]}">', 1) + f' <span class="betydelse">({e(bet.get("etikett") or m["betydelse"])})</span>'
            medl.append(f'<li>{text}</li>')
        ut.append(f'<h2>Ingår</h2><ol class="medlemmar">{"".join(medl)}</ol>')
        if fm.get('suttor'):
            ut.append(f'<h2>Suttor</h2><ul>{"".join(suttalank(s) for s in fm["suttor"])}</ul>')
    else:
        bets = fm['betydelser']
        def etikett(b):
            return b.get('etikett') if b.get('etikett') not in ENGELSKA_ETIKETTER else None
        rader = ''
        for b in bets:
            if b['dpd']:
                lemma = dpd['poster'][str(b['dpd'][0])]['lemma_1']
                namn = (f'<a href="{e(dpd_lank(lemma))}" rel="noopener" title="Öppna i DPD (id {b["dpd"][0]})">{e(lemma)}</a>')
            else:
                namn = e(etikett(b) or o['huvud'])
            rader += (f'<li><div class="rad"><span class="lemma" lang="pi">{namn}</span>'
                      f'<span class="svkort">{kursiv_lista(forsta_nivan(b))}</span></div></li>')
        ut.append(f'<h2>{len(bets)} betydelse{"r" if len(bets) > 1 else ""}</h2><ol class="betydelsevaljare">{rader}</ol>')
    if kat:
        ut.append(kommentarer(body, rubriker))
    ut.append(diskussionsruta('kategorier' if kat else 'ord', i, o['huvud'], kat))
    ut.append('</div>')
    return sida(f'{o["huvud"]} – Svenska Dhamma-Ord', ''.join(ut), '../', f'{o["huvud"]}: betydelser och svenska förslag',
                ('diskussion.js',))


def rad(i, p, o, upp=''):
    fm = p['fm']
    mapp = 'kategorier' if fm['typ'] == 'kategori' else 'ord'
    sprak = HUVUDSPRAK[fm['avsnitt']] if fm['avsnitt'] != 'Del I' else 'pi'
    sp = f' <span class="sprakord">{SPRAKTEXT[sprak]}</span>' if sprak != 'pi' else ''
    if fm['typ'] == 'kategori':
        sp = ' <span class="sprakord">kategori</span>'
    sv = kort_sv(fm)
    return (f'<li><a href="{upp}{mapp}/{i}.html"><span lang="{sprak}">{e(o["huvud"])}</span></a>{sp}'
            + (f' <span class="radsv">– {kursiv(sv)}</span>' if sv else '') + '</li>')


def hem(poster, o, ord_):
    sektioner = []
    for namn, _ in SORTERINGAR:
        grupper = ord_[namn]
        rader = ''
        if namn in ('alfabet', 'pali'):
            finns = {g['rubrik'] for g in grupper}
            bokst = ''.join(f'<a href="#{g["id"]}">{g["rubrik"]}</a>' for g in grupper if len(g['rubrik']) == 1)
            rader += f'<nav class="bokstavsrad" aria-label="Hoppa till bokstav">{bokst}</nav>'
        for g in grupper:
            rubrik = e(g['rubrik'])
            if namn == 'kategori' and g.get('kategori'):
                k = g['kategori']
                rubrik = f'<a href="kategorier/{k}.html">{e(g["rubrik"])}</a>'
            lis = ''.join(rad(i, poster[i], o[i]) for i in g['ids'] if not (namn == 'kategori' and i == g.get('kategori')))
            rader += f'<section class="grupp" id="{g["id"]}"><h2>{rubrik}</h2><ul class="ordlista">{lis}</ul></section>'
        sektioner.append(f'<section class="sortering" id="sort-{namn}" data-sortering="{namn}"{"" if namn == "alfabet" else " hidden"}>{rader}</section>')
    knappar = ''.join(f'<button type="button" data-sortering="{n}" aria-pressed="{"true" if n == "alfabet" else "false"}">{t}</button>' for n, t in SORTERINGAR)
    antal_ord = sum(1 for p in poster.values() if p['fm']['typ'] == 'ord')
    brod = f'''<div class="proto">{logo("startlogo")}
<h1>Svenska Dhamma-Ord</h1>
<p>Ett svenskt ordförråd för Dhamma som en grupp munkar tar fram tillsammans. Sök på pali, sanskrit eller svenska, med eller utan diakritik.</p>
<label for="sok">Sök</label>
<input id="sok" type="search" data-sok data-upp="" placeholder="t.ex. sati, vassa eller medvetenhet" autocomplete="off">
<ul id="traffar" aria-live="polite"></ul>
<details class="verktyg" id="verktyg" open><summary>Sortera<span id="sortnamn" class="liten"></span></summary><div class="verktygsrutor"><div class="sortknappar" role="group" aria-label="Sortera orden">{knappar}</div></div></details>
<p id="traffantal">{antal_ord} ord och {len(poster) - antal_ord} kategorier</p>
{"".join(sektioner)}</div>'''
    return sida('Svenska Dhamma-Ord', brod, '', 'Ett svenskt ordförråd för Dhamma som en grupp munkar tar fram tillsammans. Utkast.', ('ren.js',))


def om(poster, dpd):
    ord_ = [p for p in poster.values() if p['fm']['typ'] == 'ord']
    antal = {a: sum(1 for p in ord_ if p['fm']['avsnitt'] == a) for a in ['Del I'] + AVSNITT_ORDNING}
    antal_kat = len(poster) - len(ord_)
    medkomm = sum(1 for p in poster.values() if '## Kommentarer' in p['body'])
    brod = f'''<div class="dok"><h1>Om SDO</h1>
<p>Svenska Dhamma-Ord (SDO) är ett svenskt ordförråd för Dhamma som en liten grupp munkar tar fram tillsammans. Orden är gruppens. Den här sidan visar var arbetet står, så att fler i gruppen kan läsa, jämföra och svara.</p>

<h2>Så läser du sidan</h2>
<p>Varje ord har en eller flera <strong>betydelser</strong>. För pali-ord är betydelserna DPD:s, och under varje betydelse står en liten källrad med DPD:s id och en länk till DPD. Under betydelsen står förslagen på svenska, i den ordning gruppen har satt dem: <strong>förstahandsval</strong>, <strong>andrahandsval</strong> och <strong>idéer</strong>. Avvisade förslag ligger bakom en knapp.</p>
<p>Vokabulären i arbetsdokumentet var inte nivåindelad. Där står gruppens förslag därför under <strong>Förslag</strong>, utan nivå.</p>
<p>Varje ord har en egen sida med en egen adress som går att dela. Sidan går att skriva ut.</p>

<h2>Vad som ingår i den här versionen</h2>
<ul>
<li>Del I i arbetsdokumentet: {antal_kat} kategorier och {antal['Del I']} ord.</li>
<li>Vokabulären: {antal['Pali']} pali-ord, {antal['Sanskrit']} sanskrit-ord, {antal['Thailändska']} thailändska ord och {antal['Singalesiska']} singalesiskt ord.</li>
<li>Förslag, nivåer och kategorier som de står i arbetsdokumentet, och de kommentarer ur dokumentet som Jayadhamma har sparat ({medkomm} poster har kommentarer).</li>
<li>De flesta av DPD:s betydelser för de ord som finns i DPD, med förslagen på varje betydelse.</li>
<li>Sortering (alfabetiskt, kategori och avsnitt, nivå, pali-ord) och sökning. Sökningen fungerar med och utan diakritiska tecken, och behandlar ṁ och ṃ som samma bokstav.</li>
<li>Längst ned på varje ord- och kategorisida finns en ruta för diskussion. De som är inbjudna loggar in med sitt GitHub-konto och kan läsa och skriva där. Sidan ändrar inga ord eller förslag.</li>
</ul>

<h2>Källor</h2>
<ul>
<li><strong>Förslagen</strong> kommer från arbetsdokumentet i Google Docs (Svenska Dhamma-Ord, arbetsdokument 1.0). Orden är desamma som i dokumentet, utom att förslagen i vokabulären börjar med stor bokstav. Initialerna i kommentarerna är medarbetarnas.</li>
<li><strong>Digital Pāḷi Dictionary (DPD)</strong>, Bodhirasa Bhikkhu, <a href="https://www.dpdict.net/" rel="noopener">dpdict.net</a>. Version <code>{e(dpd["version"])}</code>, hämtad {e(dpd["hamtad"])}. Licens: {e(dpd["licens"])}. DPD:s text visas oförändrad. DPD skriver ṃ där SDO skriver ṁ, så båda finns på sidan.</li>
<li><strong>SuttaCentral</strong> (<a href="https://suttacentral.net/" rel="noopener">suttacentral.net</a>): länkarna till suttorna under kategorierna.</li>
<li><strong>Typsnitt:</strong> Gentium Book Plus (SIL Open Font License), som ligger på sidan och inte hämtas från något annat håll.</li>
</ul>

<h2>Version</h2>
<p>SDO-ren {e(VERSION)}, {DATUM}. Allt på sidan är utkast: inget är beslutat av gruppen.</p></div>'''
    return sida('Om SDO', brod, '', 'Vad Svenska Dhamma-Ord är, vad som ingår i den här versionen och hur man deltar.')


def inbjudan():
    """Sidan som rutan länkar till: hur man blir inbjuden till diskussionen. Inga namn eller kontaktuppgifter."""
    brod = f'''<div class="dok"><h1>Så deltar du i diskussionen</h1>
<p>Under varje ord och kategori finns en ruta där man kan prata om just det ordet. Den är för dem som är inbjudna, och man loggar in med sitt GitHub-konto. Ingen behöver svara, och ett samtal får ligga hur länge som helst. Sidan ändrar inga ord eller förslag. Hela sidan går att läsa utan konto: det är bara diskussionen som kräver inbjudan.</p>

<h2>Så blir du inbjuden</h2>
<ol>
<li>Skaffa ett GitHub-konto om du inte har ett. Det är gratis, på <a href="https://github.com/signup" rel="noopener">github.com</a>.</li>
<li>Berätta ditt GitHub-användarnamn för gruppen, där ni brukar prata. Då bjuds du in till det privata diskussionsrepot.</li>
<li>GitHub skickar en inbjudan till ditt konto, med e-post och under Notifications på github.com. Tryck <em>Accept invitation</em>. Det behövs bara en gång.</li>
</ol>

<h2>Så kommenterar du</h2>
<ol>
<li>Öppna ett ord och tryck <em>Logga in med GitHub</em> i rutan Diskussion längst ned.</li>
<li>GitHub frågar om SDO-appen får åtkomst. Tryck <em>Authorize</em>. Frågan från GitHub är bred (den nämner privata repon), men appen används bara till diskussionen.</li>
<li>Skriv ett inlägg, eller svara på någon annans.</li>
</ol></div>'''
    return sida('Så deltar du i diskussionen', brod, '', 'Hur du blir inbjuden till diskussionen på Svenska Dhamma-Ord och hur du kommenterar.')


def sokdata(poster, o, dpd):
    ut = []
    for i, p in sorted(poster.items(), key=lambda kv: o[kv[0]]['alfa']):
        fm = p['fm']
        nycklar = {normalisera(i)}
        for sp, lst in fm['former'].items():
            if sp != 'en':
                nycklar.update(normalisera(x) for x in lst)
        for b in (fm['betydelser'] if fm['typ'] == 'ord' else [fm]):
            nycklar.add(normalisera(b.get('etikett', '') or ''))
            for lst in b.get('sv', {}).values():
                nycklar.update(normalisera(x) for x in lst)
        nycklar.discard('')
        mapp = 'kategorier' if fm['typ'] == 'kategori' else 'ord'
        ut.append({'url': f'{mapp}/{i}.html', 'titel': o[i]['huvud'], 'sv': kort_sv(fm), 'nycklar': sorted(nycklar)})
    return 'window.SOK_DATA = ' + json.dumps(ut, ensure_ascii=False, separators=(',', ':')) + ';\n'


# ---------------------------------------------------------------- bygge

poster_global, o_global = {}, {}


def main():
    global poster_global, o_global
    data = Path(sys.argv[1]) if len(sys.argv) > 1 else ROT / 'data'
    ut = Path(sys.argv[2]) if len(sys.argv) > 2 else ROT / 'webb'
    poster, dpd = las(data)
    poster = {i: p for i, p in poster.items() if p['fm']['avsnitt'] != 'Engelska'}   # sidan är svensk: engelska ord visas inte
    o, ord_ = ordningar(poster)
    poster_global, o_global = poster, o
    rubriker = {i: o[i]['huvud'] for i in poster}
    if ut.exists():
        shutil.rmtree(ut)
    shutil.copytree(ROT / 'statiskt', ut)
    (ut / 'ord').mkdir()
    (ut / 'kategorier').mkdir()
    (ut / 'sok-data.js').write_text(sokdata(poster, o, dpd), encoding='utf-8')
    sidor = {'index.html': hem(poster, o, ord_), 'om.html': om(poster, dpd), 'diskussion.html': inbjudan()}
    for i, p in poster.items():
        mapp = 'kategorier' if p['fm']['typ'] == 'kategori' else 'ord'
        sidor[f'{mapp}/{i}.html'] = ordsida(i, p, o[i], dpd, rubriker)
    hashar = {f.name: hashlib.sha1(f.read_bytes()).hexdigest()[:8] for f in ut.glob('*') if f.suffix in ('.css', '.js')}
    for namn, text in sidor.items():
        text = unicodedata.normalize('NFC', text)
        for f, h in hashar.items():
            text = text.replace(f'@@{f}@@', h)
        (ut / namn).write_text(text, encoding='utf-8')
    (ut / '.nojekyll').write_text('', encoding='utf-8')
    print(f'Byggde {len(poster)} poster och {len(sidor)} sidor till {ut}')


if __name__ == '__main__':
    main()
