#!/usr/bin/env python3
"""Validera data/ för SDO-ren 0.1. Fel stoppar (utgångskod 1), varningar visas bara.

    python3 verktyg/validera.py [datamapp]
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

from sdo import ROT, las_alla

NIVAER = ['forsta', 'andra', 'experiment', 'avvisade']
AVSNITT = ['Del I', 'Pali', 'Sanskrit', 'Engelska', 'Thailändska', 'Singalesiska']
SPRAK = ['pi', 'sa', 'en', 'th', 'si']
LATINSKT = re.compile(r'^[\u0000-ɏḀ-ỿ -⁯]+$')
ID = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*$')
# Fält som hör till senare versioner. De ska inte finnas i datan för 0.1.
EJ_I_01 = ['uttal', 'sprak', 'kallor', 'relationer', 'anmarkning', 'dpd_ord', 'ursprung', 'lemma', 'ipa']
ORD_FALT = {'id', 'typ', 'avsnitt', 'nivaindelat', 'former', 'kategorier', 'betydelser', 'status'}
KAT_FALT = {'id', 'typ', 'avsnitt', 'former', 'sv', 'medlemmar', 'suttor', 'status'}
BET_FALT = {'id', 'etikett', 'dpd', 'sv', 'nya'}


def validera(data=None):
    data = Path(data) if data else ROT / 'data'
    fel, varn = [], []
    poster, problem = las_alla(data)
    fel += problem
    dpd = json.loads((ROT / 'extern' / 'dpd' / 'dpd-urval.json').read_text(encoding='utf-8'))['poster']
    kat_ids = {i for i, p in poster.items() if p['fm'].get('typ') == 'kategori'}
    medlem_av = {}
    for i, p in poster.items():
        fm = p['fm']
        sokvag = p['path']
        if sokvag.stem != i:
            fel.append(f'{i}: id och filnamn skiljer sig ({sokvag.name})')
        if not ID.match(str(i)):
            fel.append(f'{i}: id har tecken som inte är a–z, 0–9 och bindestreck')
        raw = sokvag.read_text(encoding='utf-8')
        if unicodedata.normalize('NFC', raw) != raw:
            fel.append(f'{i}: filen är inte i NFC')
        typ = fm.get('typ')
        if typ not in ('ord', 'kategori'):
            fel.append(f'{i}: typ måste vara ord eller kategori')
            continue
        tillat = ORD_FALT if typ == 'ord' else KAT_FALT
        for k in fm:
            if k in EJ_I_01:
                fel.append(f'{i}: fältet {k} hör inte till 0.1')
            elif k not in tillat:
                fel.append(f'{i}: okänt fält {k}')
        if fm.get('avsnitt') not in AVSNITT:
            fel.append(f'{i}: avsnitt måste vara något av {AVSNITT}')
        if fm.get('status') != 'utkast':
            fel.append(f'{i}: status ska vara utkast (ändras bara av en människa)')
        if not fm.get('former'):
            fel.append(f'{i}: former saknas')
        for s, lst in (fm.get('former') or {}).items():
            if s not in SPRAK:
                fel.append(f'{i}: okänt språk {s} i former')
            if not isinstance(lst, list) or not lst:
                fel.append(f'{i}: former.{s} ska vara en lista')
                continue
            for x in lst:
                if not isinstance(x, str) or not LATINSKT.match(x):
                    fel.append(f'{i}: formen {x!r} har andra tecken än latinska (skriftformer ingår inte i 0.1)')
        # text som är SDO:s egen ska skriva ṁ
        egna = []
        for lst in (fm.get('former') or {}).values():
            egna += lst if isinstance(lst, list) else []
        if typ == 'kategori':
            for n, lst in (fm.get('sv') or {}).items():
                if n not in NIVAER:
                    fel.append(f'{i}: okänd nivå {n}')
                egna += lst
            if not (fm.get('sv') or {}).get('forsta'):
                varn.append(f'{i}: kategorin har inget förstahandsval')
            for m in fm.get('medlemmar', []):
                mid = m if isinstance(m, str) else m['id']
                if mid not in poster:
                    fel.append(f'{i}: medlemmen {mid} finns inte')
                    continue
                if poster[mid]['fm'].get('typ') == 'kategori':
                    continue        # en kategori kan vara medlem i en annan (taṇhā i paṭiccasamuppāda)
                medlem_av.setdefault(mid, []).append(i)
                if not isinstance(m, str) and m.get('betydelse'):
                    if m['betydelse'] not in {b['id'] for b in poster[mid]['fm']['betydelser']}:
                        fel.append(f'{i}: medlemmen {mid} har ingen betydelse {m["betydelse"]}')
            for s in fm.get('suttor', []):
                if not (s.get('uid') or s.get('url')):
                    fel.append(f'{i}: sutta utan uid eller url')
        else:
            bets = fm.get('betydelser') or []
            if not bets:
                fel.append(f'{i}: inga betydelser')
            ids = [b.get('id') for b in bets]
            if len(set(ids)) != len(ids):
                fel.append(f'{i}: betydelserna har inte unika id')
            for b in bets:
                bid = f'{i}/{b.get("id")}'
                for k in b:
                    if k in EJ_I_01:
                        fel.append(f'{bid}: fältet {k} hör inte till 0.1')
                    elif k not in BET_FALT:
                        fel.append(f'{bid}: okänt fält {k}')
                if not isinstance(b.get('dpd'), list):
                    fel.append(f'{bid}: dpd ska vara en lista (tom om ordet inte finns i DPD)')
                for d in b.get('dpd', []):
                    if str(d) not in dpd:
                        fel.append(f'{bid}: DPD-id {d} finns inte i extern/dpd/dpd-urval.json')
                    elif not (dpd[str(d)].get('meaning_1') or dpd[str(d)].get('meaning_2')):
                        varn.append(f'{bid}: DPD {d} har ingen betydelse i urvalet')
                sv = b.get('sv') or {}
                alla = []
                for n, lst in sv.items():
                    if n not in NIVAER:
                        fel.append(f'{bid}: okänd nivå {n}')
                    if not isinstance(lst, list) or not lst or not all(isinstance(x, str) and x.strip() for x in lst):
                        fel.append(f'{bid}: nivån {n} ska vara en icke-tom lista med text')
                        continue
                    alla += lst
                    egna += lst
                if len(set(alla)) != len(alla):
                    varn.append(f'{bid}: samma förslag står två gånger')
                nya = b.get('nya', [])
                if nya and not set(nya) <= set(alla):
                    fel.append(f'{bid}: nya innehåller förslag som inte finns i sv: {sorted(set(nya) - set(alla))}')
                if not alla:
                    varn.append(f'{bid}: betydelsen har inga förslag')
                egna.append(b.get('etikett') or '')
            for k in fm.get('kategorier', []):
                if k not in kat_ids:
                    fel.append(f'{i}: kategorin {k} finns inte')
        if any('ṃ' in x or 'Ṃ' in x for x in egna):
            fel.append(f'{i}: SDO:s egen text har ṃ (ska vara ṁ)')
        body = p['body']
        if body and not body.startswith('## Kommentarer'):
            fel.append(f'{i}: texten efter front matter ska börja med "## Kommentarer"')
        for m in re.finditer(r'\[\[([^\]]+)\]\]', body):
            if m.group(1) not in poster:
                varn.append(f'{i}: kommentaren länkar till {m.group(1)}, som inte finns')
    # medlemskap åt båda hållen
    for i, p in poster.items():
        if p['fm'].get('typ') == 'ord':
            if sorted(p['fm'].get('kategorier', [])) != sorted(medlem_av.get(i, [])):
                fel.append(f'{i}: kategorier ({p["fm"].get("kategorier", [])}) stämmer inte med kategoriernas medlemmar ({medlem_av.get(i, [])})')
    if len(kat_ids) != 15:
        varn.append(f'{len(kat_ids)} kategorier (arbetsdokumentets Del I har 15)')
    return poster, fel, varn


def main():
    poster, fel, varn = validera(sys.argv[1] if len(sys.argv) > 1 else None)
    for v in varn:
        print('VARNING', v)
    for f in fel:
        print('FEL', f)
    ord_ = sum(1 for p in poster.values() if p['fm'].get('typ') == 'ord')
    print(f'{ord_} ord och {len(poster) - ord_} kategorier: {len(fel)} fel, {len(varn)} varningar.')
    sys.exit(1 if fel else 0)


if __name__ == '__main__':
    main()
