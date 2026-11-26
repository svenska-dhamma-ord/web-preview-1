"""Gemensamma funktioner för SDO-prototypen: läsa poster och normalisera text för sökning."""
import json
import re
import unicodedata
from pathlib import Path

import yaml

ROT = Path(__file__).resolve().parent.parent
DATA = ROT / 'data'
DPD_URVAL = ROT / 'extern' / 'dpd' / 'dpd-urval.json'

# [[id]] i brödtext blir en länk till posten med det id:t.
WIKILANK = re.compile(r'\[\[([a-z0-9]+(?:-[a-z0-9]+)*)\]\]')


def las_post(path):
    """Läs en Markdown-fil med YAML-front matter. Returnerar (front matter, brödtext)."""
    text = path.read_text(encoding='utf-8')
    m = re.match(r'^---\n(.*?)\n---\n?(.*)$', text, re.S)
    if not m:
        raise ValueError('front matter saknas')
    fm = yaml.safe_load(m.group(1))
    if not isinstance(fm, dict):
        raise ValueError('front matter är inte en samling fält')
    return fm, m.group(2).strip()


def las_alla(data=DATA):
    """Läs alla poster och kategorier.

    Returnerar (poster, problem): poster med id som nyckel, och en lista med
    beskrivningar av filer som inte kunde läsas eller har ett id som redan finns.
    """
    poster, problem = {}, []
    for path in sorted(Path(data).glob('*/*.md')):
        namn = path.relative_to(Path(data).parent)
        try:
            fm, body = las_post(path)
        except (ValueError, yaml.YAMLError) as fel:
            problem.append(f'{namn}: kan inte läsas: {str(fel).splitlines()[0]}')
            continue
        pid = fm.get('id', path.stem)
        if pid in poster:
            problem.append(f'{namn}: id "{pid}" finns redan i {poster[pid]["path"].relative_to(Path(data).parent)}')
            continue
        poster[pid] = {'fm': fm, 'body': body, 'path': path}
    return poster, problem


def alla_poster(data=DATA):
    """Som las_alla, men avbryter om något inte kunde läsas."""
    poster, problem = las_alla(data)
    if problem:
        raise SystemExit('\n'.join(['Kan inte läsa datan:'] + problem))
    return poster


def normalisera(s):
    """Sökform: utan diakritik och andra kombinerande tecken, gemener, utan mellanslag,
    bindestreck och apostrofer.

    ṁ och ṃ blir båda m, så att stavningsvalet inte påverkar sökningen. Samma regler
    finns i JavaScript i bygg.py och måste hållas lika.
    """
    s = unicodedata.normalize('NFD', s.lower())
    s = ''.join(ch for ch in s if not unicodedata.category(ch).startswith('M'))
    return re.sub(r"[\s\-'’]", '', s)


def medlem_id(m):
    return m if isinstance(m, str) else m['id']


def former_text(v):
    return v if isinstance(v, str) else ', '.join(v)


def las_dpd(path=DPD_URVAL):
    """Hämtade DPD-uppgifter (se hamta_dpd.py), eller None om de inte finns."""
    return json.loads(Path(path).read_text(encoding='utf-8')) if Path(path).exists() else None


def dpd_ids(b):
    """DPD-id för en betydelse på en ordsida, som lista: ett tal, en lista eller inget alls."""
    d = b.get('dpd')
    return [] if d is None else ([d] if isinstance(d, int) else list(d))
