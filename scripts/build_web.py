"""Data for the visual wiki pages -> data/web/{heroes,items,map,monsters}.json + icons (data/icons) + data/web/map.webp.

heroes: job stats and the real command-card cell of each skill (abpx/abpy, or the stock Buttonpos of the base ability).
items : one entry per item name (the map keeps several ids per item), with icon, tooltip, price and sources.
map   : shops with their stock, NPCs, travel points and crates, in percent of the map image.
monsters: monsters and bosses with their spawn zones and points (data/wiki/spawns.json), drops, quests and counter jobs.
Needs scripts/extract_all.py, scripts/stock.py and scripts/spawns.py first. Usage: python3 -I scripts/build_web.py
"""
import collections, io, json, os, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stock  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = os.path.dirname(HERE)
W, WEB, ICONS = (os.path.join(ROOT, 'data', d) for d in ('wiki', 'web', 'icons'))
ICON_URL = 'https://media.githubusercontent.com/media/ofeerist/PeonRogue-2/HEAD/peon/Assets/Modules/Resources/Icons/iconsPng/{}/{}.png'
CARD = {'Move': 'BTNMove', 'Stop': 'BTNStop', 'Hold': 'BTNHoldPosition', 'Attack': 'BTNAttack', 'Patrol': 'BTNPatrol', 'Learn': 'BTNSkillz'}


def rj(p):
    with open(os.path.join(ROOT, 'data', p)) as f:
        return json.load(f)


U, I, A, P = rj('wiki/units.json'), rj('wiki/items.json'), rj('wiki/abilities.json'), rj('wiki/placed-units.json')
ART = {re.sub(r'\.\w+$', '', k).replace('/', '\\').lower(): v['png'] for k, v in rj('wiki/assets.json')['images'].items()}
DB = stock.load()
want = {}  # icon file -> stock folder, still to download


def val(o, f):
    return stock.value(DB, o, f)[0]


def icon(path):
    """Icon path of the game -> file name in data/icons (made from the map art, or queued for download)."""
    if not path:
        return None
    path = re.sub(r'\.\w{3}$', '', str(path).split(',')[0].replace('/', '\\'))
    name = path.split('\\')[-1] + '.png'
    dst = os.path.join(ICONS, name)
    if not os.path.exists(dst):
        if path.lower() in ART:
            Image.open(os.path.join(W, ART[path.lower()])).convert('RGBA').resize((64, 64), Image.LANCZOS).save(dst, optimize=True)
        else:
            want[name] = 'passivebuttons' if 'passivebuttons' in path.lower() else 'commandbuttons'
    return name


def fetch_icons():
    def get(kv):
        name, folder = kv
        for d in (folder, 'commandbuttons', 'passivebuttons'):
            try:
                b = urllib.request.urlopen(ICON_URL.format(d, name[:-4].lower()), timeout=15).read()
                Image.open(io.BytesIO(b)).convert('RGBA').resize((64, 64), Image.LANCZOS).save(os.path.join(ICONS, name), optimize=True)
                return None
            except OSError:
                continue
        return name
    with ThreadPoolExecutor(8) as ex:
        return sorted(filter(None, ex.map(get, want.items())))


def color(s):
    """WC3 colour codes -> [[text, '#rrggbb' | null], ...] with \\n for |n."""
    out, cur = [], None
    for t in re.split(r'(\|c[0-9a-fA-F]{8}|\|r|\|n)', s or '', flags=re.I):
        low = t.lower()
        if low.startswith('|c') and len(t) == 10:
            cur = '#' + t[4:].lower()
        elif low == '|r':
            cur = None
        elif t:
            t = '\n' if low == '|n' else t
            if out and out[-1][1] == cur:
                out[-1][0] += t
            else:
                out.append([t, cur])
    return out


def plain(s):
    return re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', s or '', flags=re.I).replace('|n', ' ').strip()


def num(v):
    try:
        v = float(v)
        return int(v) if v == int(v) else round(v, 2)
    except (TypeError, ValueError):
        return None


def heroes():
    out = []
    for j in rj('skills.json')['jobs']:
        o = U[j['unit']]
        g = lambda f: num(val(o, f))
        cells = {}
        for s in j['skills']:
            a = A[s['id']]
            sx, sy = (DB.get(a['base'], {}).get('buttonpos', '') + ',').split(',')[:2]
            x, y = a['fields'].get('abpx'), a['fields'].get('abpy')
            x, y = (num(sx) if x is None else x), (num(sy) if y is None else y)
            if a['base'] == 'ANcl':  # Channel has no stock Buttonpos entry; the game default is column 2, row 2 in every job here
                x, y = 2 if x is None else x, 2 if y is None else y
            if x is not None and y is not None and 0 <= x < 4 and 0 <= y < 3:
                cells[s['id']] = {'name': s['title'], 'alt': s['name'], 'slot': y * 4 + x}
        dup = [k for k, n in collections.Counter(c['slot'] for c in cells.values()).items() if n > 1]
        assert not dup, (j['name'], cells)
        out.append({'name': j['name'], 'str': g('ustr'), 'agi': g('uagi'), 'int': g('uint'), 'strUp': g('ustp'), 'agiUp': g('uagp'), 'intUp': g('uinp'),
                    'primary': val(o, 'upra'), 'hp': g('uhpm'), 'mp': g('umpm'), 'armor': g('udef'), 'armorType': val(o, 'udty'), 'speed': g('umvs'),
                    'dmg': g('ua1b'), 'dice': g('ua1d'), 'sides': g('ua1s'), 'cooldown': g('ua1c'), 'range': g('ua1r'), 'cells': list(cells.values())})
    return out


NOT_BOSS = {'nmrm', 'n0CG', 'n0B4', 'n0B5', 'n02A', 'n0AU'}  # one point on the map, but ordinary or escort units

def monsters(pos, near, slug_of):
    S, M = rj('wiki/spawns.json'), rj('wiki/monsters.json')
    box = lambda r: [*pos(r[0], r[3]), round((r[2] - r[0]) / 327.68, 2), round((r[3] - r[1]) / 327.68, 2)]
    zones = [{'id': int(z), 'name': o['name'], 'rects': [box(r) for r in o['rects']]} for z, o in S['zones'].items()]
    zones.append({'id': 0, 'name': S['arena']['name'], 'rects': [box(r) for r in S['arena']['rects']]})
    quests, counters, target = collections.defaultdict(list), {}, set()
    for q in rj('quests.json')['quests']:
        for b in q['bosses']:
            if q['id'] not in [x['id'] for x in quests[b['type']]]:
                quests[b['type']].append({'id': q['id'], 'name': q['name']})
            if b['counters']:
                counters[b['type']] = [{k: v for k, v in c.items() if k in ('kind', 'element', 'elements', 'jobs', 'inferred') and v} for c in b['counters']]
            if b['why'] != 'hunt target':
                target.add(b['type'])
    loot = collections.defaultdict(list)
    for t in rj('wiki/loot-tables.json').values():
        for u in {k['unit'][:4] for k in t['killed'] if 'unit' in k}:
            loot[u] += [(e['item'], e.get('name'), e['pct']) for roll in t['rolls'] for e in roll]
    title = {q['id']: q['name'] for q in rj('quests.json')['quests']}
    out = []
    for u in list(M) + [x for x in S['units'] if x not in M]:
        e, o, db = S['units'].get(u, {}), U.get(u), DB.get(u, {})
        get = lambda f, k: val(o, f) if o else db.get(k)
        pts = e.get('points', [])
        hunt = any(p['how'] == 'hunt' for p in pts)
        boss = u not in NOT_BOSS and (u in target or u[0].isupper() or hunt or (not e.get('zones') and len(pts) == 1))
        r = {'id': u, 'name': plain((o or {}).get('name') or M.get(u, {}).get('name') or db.get('name') or (DB.get(o['base'], {}).get('name') if o else None) or u)}
        ic = icon(get('uico', 'art'))
        proper = plain(str((val(o, 'upro') if o and u[0].isupper() else None) or '').split(',')[0])
        lv = max([p.get('level', 0) for p in pts] or [0]) or (None if u[0].isupper() else num(get('ulev', 'level')))
        near_pts = []
        for p in pts:
            c = next((q for q in near_pts if q['how'] == p['how'] and abs(q['x'] - p['x']) < 1200 and abs(q['y'] - p['y']) < 1200), None)
            if c and not boss:
                c['n'] = c.get('n', 1) + 1
            else:
                near_pts.append(dict(p))
        points = [{'pos': pos(p['x'], p['y']), 'near': near(p['x'], p['y']), **{k: p[k] for k in ('how', 'n', 'neutral', 'approx', 'src') if p.get(k)},
                   **({'by': plain((U.get(p['by']) or {}).get('name') or p['by'])} if p.get('by') else {})} for p in near_pts]
        got = {}
        for i, n, pct in [(d['item'], d['name'], d['base_kill_pct']) for d in M.get(u, {}).get('drops', [])] + loot[u]:
            k = slug_of.get(i) or n or i
            got[k] = max(got.get(k, {'pct': 0}), {'name': plain(n or i), 'pct': pct, **({'item': slug_of[i]} if i in slug_of else {})}, key=lambda d: d['pct'])
        for k, v in (('proper', proper if proper and proper != r['name'] else None), ('icon', ic), ('level', lv), ('boss', bool(boss)), ('hidden', bool(e.get('hidden'))),
                     ('zones', [{k: v for k, v in z.items() if k != 'fn'} for z in e.get('zones', [])]), ('points', points), ('arena', sorted({a['team'] for a in e.get('arena', [])})),
                     ('drops', sorted(got.values(), key=lambda d: -d['pct'])), ('quests', quests.get(u) or (boss and [{'id': q, 'name': title[q]} for q in e.get('quests', [])])), ('counters', counters.get(u)), ('fish', bool(e.get('fish'))),
                     ('why', S['unplaced'].get(u, {}).get('why'))):
            if v:
                r[k] = v
        out.append(r)
    return {'zones': zones, 'monsters': out}

def main():
    os.makedirs(WEB, exist_ok=True)
    hs = heroes()
    card = {k: icon('ReplaceableTextures\\CommandButtons\\' + v) for k, v in CARD.items()}

    T = rj('wiki/terrain.json')
    x0, y0, x1, y1 = T['bounds']
    pos = lambda x, y: [round((x - x0) / (x1 - x0) * 100, 2), round((y1 - y) / (y1 - y0) * 100, 2)]
    im = Image.open(os.path.join(W, 'terrain.png')).convert('RGB')
    im.save(os.path.join(WEB, 'map.webp'), quality=72, method=6)
    regions = rj('wiki/regions.json')
    with open(os.path.join(ROOT, 'data/map/extract/war3map.j'), encoding='utf8', errors='replace') as f:
        travel = [(plain(n), regions[r]['rect']) for n, r in re.findall(r'call Travel_AddDestination\("([^"]*)" , gg_rct_(\w+)', f.read()) if r in regions]
    travel = [(n, ((a + c) / 2, (b + d) / 2)) for n, (a, b, c, d) in travel]
    near = lambda x, y: min(travel, key=lambda t: (t[1][0] - x) ** 2 + (t[1][1] - y) ** 2)[0]

    # items, one entry per visible name
    slug_of, items = {}, {}
    slug = lambda s: re.sub(r'[^a-z0-9]+', '-', s.lower().replace("'", '')).strip('-')
    key_of = lambda i: plain(re.sub(r'^BAZAAR ', '', plain(I[i]['name'] or i)))
    for i in sorted(I, key=lambda i: (i[:1] in 'fq', I[i]['name'] or '')):  # originals before their gear copies
        e = I[i]
        k = slug(key_of(i))
        if not k or re.fullmatch(r'[\d.,+ ]+(CS|G|K|BP)?', key_of(i), re.I):  # price labels of exchange shops
            continue
        slug_of[i] = k
        tip = e['fields'].get('utub') or e['fields'].get('ides') or ''
        rec = items.setdefault(k, {'name': key_of(i), 'ids': []})
        rec['ids'].append(i)
        ic = icon(val(e, 'iico'))
        for f, v in (('icon', ic), ('tip', color(tip) if tip else None), ('gold', num(val(e, 'igol'))), ('level', num(val(e, 'ilev')))):
            if v and not rec.get(f):
                rec[f] = v
    src = rj('wiki/item-sources.json')
    drops, other = collections.defaultdict(dict), collections.defaultdict(set)
    placed = rj('wiki/spawns.json')['units']
    for uid, m in rj('wiki/monsters.json').items():
        for d in m['drops']:
            if d['item'] in slug_of:
                n = m['name'] or DB.get(uid, {}).get('name') or uid
                dd = drops[slug_of[d['item']]]
                dd[n] = max(dd.get(n, (0, False, '')), (d['base_kill_pct'], uid in placed, uid))
    for i, e in src.items():
        if i in slug_of:
            for s in e['sources']:
                who = [w for w in s['from'] if not re.match(r'destructible|\w{4}_\d{4}$', w)]
                if s['how'] == 'loot' and who:
                    other[slug_of[i]].update(f'{w} ({s["pct"]:g}%)' for w in who)
                elif s['how'] == 'script' and who:
                    other[slug_of[i]].update(who)
                elif s['how'].startswith('table '):
                    t = s['how'][6:].split('[')[0]
                    lab = {'FishLoot': 'Câu cá', 'ChocoboDigItem': 'Chocobo đào', 'BazaarGoodItem': 'Bazaar', 'BazaarResultItem': 'Bazaar', 'HuntRewardItem': 'Thưởng Hunt',
                           'ForgeRecipeResult': 'Lò rèn', 'RecipeResult': 'Ghép đồ', 'CelestialWeapon': 'Celestial', 'WandererReward': 'Đổi với Wanderer'}.get(t)
                    if lab:
                        other[slug_of[i]].add(lab)

    # shops
    extra = collections.defaultdict(list)
    for r in rj('wiki/shop-stock.json'):
        extra[r['shop']].append(r['item'])
    points = []
    for u in P:
        o = U.get(u['type'])
        f = o['fields'] if o else {}
        sold = [x for k in ('usei', 'umki') for x in str(f.get(k, '')).split(',') if len(x) == 4]
        dyn = extra.get(f"{u['type']}_{u['n']:04d}", [])
        units = [x for x in str(f.get('useu', '')).split(',') if len(x) == 4]
        name = plain(u['name'] or DB.get(u['type'], {}).get('name') or u['type'])
        base = {'id': f"{u['type']}-{u['n']}", 'name': name, 'pos': pos(u['x'], u['y']), 'near': near(u['x'], u['y'])}
        ic = icon(val(o, 'uico') if o else DB.get(u['type'], {}).get('art'))
        if ic:
            base['icon'] = ic
        if sold or dyn:
            g = [slug_of[x] for x in dict.fromkeys(sold) if x in slug_of]
            d = [slug_of[x] for x in dict.fromkeys(dyn) if x in slug_of and slug_of[x] not in g]
            points.append({**base, 'kind': 'shop', 'items': list(dict.fromkeys(g)), **({'later': list(dict.fromkeys(d))} if d else {})})
        elif units:
            jobs = [{'name': plain((U.get(x) or {}).get('name') or DB.get(x, {}).get('name') or x), 'icon': icon(val(U[x], 'uico')) if x in U else None} for x in units]
            points.append({**base, 'kind': 'job' if name.startswith('Shrine') else 'shop', 'units': jobs, 'items': []})
        elif u['player'] in (8, 9, 27) and o and re.search(r'[a-z]', str(f.get('unam', ''))) and u['type'][0] not in 'eoh' and f.get('utub') is None and u['player'] != 27 and not re.search(r'\b(Male|Female|Child)\b', name):
            points.append({**base, 'kind': 'npc'})
    for n, (x, y) in travel:
        points.append({'id': 'travel-' + slug(n), 'name': n, 'pos': pos(x, y), 'near': n, 'kind': 'travel'})
    seen = set()
    for t in rj('wiki/loot-tables.json').values():
        got = [{'item': slug_of[e['item']], 'pct': e['pct']} for roll in t['rolls'] for e in roll if e['item'] in slug_of]
        for k in t['killed']:
            if 'destructible' in k and 'x' in k and (k['x'], k['y']) not in seen and got:
                seen.add((k['x'], k['y']))
                points.append({'id': f"crate-{k['x']}_{k['y']}", 'name': 'Thùng / hòm', 'pos': pos(k['x'], k['y']), 'near': near(k['x'], k['y']), 'kind': 'crate', 'drops': got})
    for p in points:
        for how in ('items', 'later'):
            for s in p.get(how, ()):
                items[s].setdefault('shops', []).append(p['id'])
    for k, r in items.items():
        if k in drops:
            r['drops'] = sorted(([n, c, uid] for n, (c, _, uid) in drops[k].items()), key=lambda x: (-x[1], x[0]))
        if other.get(k):
            r['other'] = sorted(other[k])

    mons = monsters(pos, near, slug_of)
    bad = set(fetch_icons())
    for r in mons['monsters']:
        if r.get('icon') in bad:
            del r['icon']
    for r in items.values():
        if r.get('icon') in bad:
            del r['icon']
    for p in points:
        if p.get('icon') in bad:
            del p['icon']
    out = {'heroes': {'card': {k: v for k, v in card.items() if v not in bad}, 'jobs': hs}, 'items': [{'slug': k, **r} for k, r in sorted(items.items(), key=lambda kv: ('icon' not in kv[1], kv[0]))], 'map': {'points': points}, 'monsters': mons}
    for n, o in out.items():
        with open(os.path.join(WEB, n + '.json'), 'w') as f:
            json.dump(o, f, ensure_ascii=False, separators=(',', ':'))
    print('jobs', len(hs), 'items', len(items), 'with icon', sum('icon' in r for r in items.values()), 'in shops', sum('shops' in r for r in items.values()),
          'points', dict(collections.Counter(p['kind'] for p in points)), 'icons not found', len(bad), sorted(bad)[:12])
    for f in sorted(os.listdir(WEB)):
        print(f, os.path.getsize(os.path.join(WEB, f)) // 1024, 'KB')


if __name__ == '__main__':
    main()
