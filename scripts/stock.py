"""Stock WC3 (Reforged 2.0) object data: the values a map object inherits when the map does not change them.

Source: public GitHub repo MatthewMarinets/war3-ap-maps, gamedata/2_0 (text tables). Cached in data/stock/ (gitignored).
Usage: python3 -I scripts/stock.py            download the tables
       stock.load() -> {id: {column (lowercase): value}}   units, items and abilities in one dict
"""
import glob, os, re, subprocess
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, 'data', 'stock')
REPO = 'MatthewMarinets/war3-ap-maps'
SLK = ('unitbalance', 'unitweapons', 'unitdata', 'unitui', 'unitabilities', 'itemdata', 'abilitydata')
RACES = ('campaign', 'human', 'neutral', 'nightelf', 'orc', 'undead')
# w3u/w3t/w3a field -> stock column
COL = {
    'unam': 'name', 'upro': 'propernames', 'ulev': 'level', 'ustr': 'str', 'uagi': 'agi', 'uint': 'int', 'ustp': 'strplus', 'uagp': 'agiplus',
    'uinp': 'intplus', 'upra': 'primary', 'uhpm': 'hp', 'umpi': 'mana0', 'umpm': 'manan', 'udef': 'def', 'udty': 'deftype', 'umvs': 'spd',
    'ua1b': 'dmgplus1', 'ua1d': 'dice1', 'ua1s': 'sides1', 'ua1c': 'cool1', 'ua1r': 'rangen1', 'ua1t': 'atktype1', 'uico': 'art',
    'iico': 'art', 'igol': 'goldcost', 'ilev': 'level', 'aart': 'art',
}


def download():
    os.makedirs(DIR, exist_ok=True)
    out = subprocess.run(['gh', 'api', f'repos/{REPO}/git/trees/HEAD?recursive=1', '-q', '.tree[].path'], capture_output=True, text=True, check=True).stdout
    want = [p for p in out.split() if p.startswith('gamedata/2_0/') and
            (os.path.basename(p) in [s + '.slk' for s in SLK] or re.search(r'(func|strings)\.txt$', p))]

    old = [f'gamedata/1_30_4/units/{s}.slk' for s in ('unitbalance', 'unitweapons', 'unitdata')]  # rows 2.0 no longer has (e.g. Hapm)
    old += [f'gamedata/1_30_4/units/{r}unitfunc.txt' for r in RACES]  # icon paths: 2.0 moved them out of the text tables

    def get(p):
        b = subprocess.run(['gh', 'api', '-H', 'Accept: application/vnd.github.raw', f'repos/{REPO}/contents/{p}'], capture_output=True, check=True).stdout
        with open(os.path.join(DIR, ('old-' if p in old else '') + os.path.basename(p)), 'wb') as f:
            f.write(b)
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(get, want + old))
    print('files', len(want), '->', DIR)


def slk(path):
    rows, x, y = {}, 1, 1
    for line in open(path, encoding='utf-8-sig', errors='replace'):
        if line[:2] not in ('C;', 'F;'):
            continue
        m = re.match(r'[CF];(.*?)(?:K(.*))?$', line.rstrip('\r\n')) if line[0] == 'C' else re.match(r'F;(.*)()$', line.rstrip('\r\n'))
        for p in m[1].split(';'):
            if p[:1] == 'X' and p[1:].isdigit():
                x = int(p[1:])
            elif p[:1] == 'Y' and p[1:].isdigit():
                y = int(p[1:])
        if line[0] == 'C' and m[2] is not None:
            rows.setdefault(y, {})[x] = m[2].strip('"')
    head = {c: v.lower() for c, v in rows.pop(1).items()}
    return {r[1]: {head[c]: v for c, v in r.items() if c in head} for r in rows.values() if 1 in r}


def load():
    db = {}
    for s in SLK:
        for i, r in slk(os.path.join(DIR, s + '.slk')).items():
            db.setdefault(i, {}).update(r)
    for s in ('unitbalance', 'unitweapons', 'unitdata'):
        for i, r in slk(os.path.join(DIR, f'old-{s}.slk')).items():
            for k, v in r.items():
                db.setdefault(i, {}).setdefault(k, v)
    for f in sorted(f for f in glob.glob(os.path.join(DIR, '*.txt')) if not os.path.basename(f).startswith('old-')):
        cur = None
        for line in open(f, encoding='utf-8-sig', errors='replace'):
            line = line.strip()
            if m := re.fullmatch(r'\[(\w{4})\]', line):
                cur = db.setdefault(m[1], {})
            elif cur is not None and '=' in line and not line.startswith('//'):
                k, v = line.split('=', 1)
                k, v = k.lower(), v.strip('"')
                if k == 'name' or not cur.get(k):  # display names win over the internal ones in unitui.slk
                    cur[k] = v
    for r in RACES:
        cur = None
        for line in open(os.path.join(DIR, f'old-{r}unitfunc.txt'), encoding='utf-8-sig', errors='replace'):
            if m := re.match(r'\[(\w{4})\]', line):
                cur = db.setdefault(m[1], {})
            elif cur is not None and (m := re.match(r'Art=(\S+)', line, re.I)) and not cur.get('art'):
                cur['art'] = m[1]
    return db


def value(db, obj, field):
    """(value, 'map'|'stock') of a field of an extracted object, or (None, None)."""
    for k in (field, field + '1'):
        if k in obj['fields']:
            return obj['fields'][k], 'map'
    v = db.get(obj['base'], {}).get(COL.get(field, field))
    return (v, 'stock') if v not in (None, '', '-', '_', ' - ') else (None, None)


if __name__ == '__main__':
    download()
