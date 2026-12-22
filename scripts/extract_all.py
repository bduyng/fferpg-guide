"""Extract everything the wiki can use from the unpacked map -> data/wiki/*.json + data/wiki/art/ (PNG).

Every record keeps where it came from (`src`: map file, or JASS function + line). Values absent from the
map (inherited from stock WC3 objects) are never guessed: the record only lists its `base` id.
coverage.json says, per map file, what was done with it; anything unhandled shows up as "unhandled".
Usage: python3 -I scripts/extract_all.py [objects|art|world|script|monsters|coverage ...]   (default: all)
"""
import collections, hashlib, io, json, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w3obj  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

ROOT = os.path.dirname(HERE)
EXT = os.path.join(ROOT, 'data', 'map', 'extract')
OUT = os.path.join(ROOT, 'data', 'wiki')
VERSION = '0.9.8.0'
KINDS = {  # kind -> (extension, has level ints, name field)
    'units': ('w3u', False, 'unam'), 'items': ('w3t', False, 'unam'), 'abilities': ('w3a', True, 'anam'),
    'buffs': ('w3h', False, 'fnam'), 'destructables': ('w3b', False, 'bnam'), 'doodads': ('w3d', True, 'dnam'),
    'upgrades': ('w3q', True, 'gnam1'),
}
RAW = r"'([A-Za-z0-9]{4})'"


def rd(name, mode='rb'):
    with open(os.path.join(EXT, name), mode) as f:
        return f.read()


def save(name, obj):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), 'w') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def load(name):
    with open(os.path.join(OUT, name)) as f:
        return json.load(f)


def plain(s):
    s = re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', s, flags=re.I)
    return re.sub(r'\|n', '\n', s, flags=re.I).strip()


def map_files():
    for r, _, fs in os.walk(EXT):
        for f in fs:
            yield os.path.relpath(os.path.join(r, f), EXT)


def strings():
    t = rd('war3map.wts').decode('utf-8-sig', 'replace').replace('\r\n', '\n')
    return {int(n): v for n, v in re.findall(r'^STRING (\d+)\n(?://[^\n]*\n)*\{\n(.*?)\n?\}', t, re.S | re.M)}


# ---------------------------------------------------------------- objects
def objects():
    wts = strings()

    def res(v):
        if isinstance(v, str):
            return re.sub(r'TRIGSTR_(-?\d+)', lambda m: wts.get(int(m[1]), m[0]), v)
        return round(v, 5) if isinstance(v, float) else v

    for kind, (ext, lv, name_f) in KINDS.items():
        out = {}
        for f in (f'war3map.{ext}', f'war3mapSkin.{ext}'):
            if not os.path.exists(os.path.join(EXT, f)):
                continue
            for oid, o in w3obj.parse(os.path.join(EXT, f), lv).items():
                e = out.setdefault(oid, {'name': None, 'base': o['base'], 'custom': o['base'] != oid, 'src': [], 'fields': {}})
                e['src'].append(f)
                e['fields'].update({k: res(v) for k, v in o['mods'].items()})
        for e in out.values():
            n = e['fields'].get(name_f)
            e['name'] = plain(n) if n else None
        save(f'{kind}.json', out)
        print(kind, len(out), 'named', sum(1 for e in out.values() if e['name']))


# ---------------------------------------------------------------- art
def decode_blp(b):
    """BLP1 with a palette by hand (Pillow drops its alpha); JPEG ones go through Pillow."""
    comp, abits, w, h = struct.unpack_from('<4i', b, 4)
    if comp == 0:
        return Image.open(io.BytesIO(b)).convert('RGBA'), 'jpeg'
    o, = struct.unpack_from('<i', b, 28)
    pal = np.frombuffer(b, np.uint8, 1024, 156).reshape(256, 4)
    px = pal[np.frombuffer(b, np.uint8, w * h, o)][:, [2, 1, 0, 3]].copy()
    if abits == 8:
        px[:, 3] = np.frombuffer(b, np.uint8, w * h, o + w * h)
    elif abits == 1:
        px[:, 3] = np.unpackbits(np.frombuffer(b, np.uint8, (w * h + 7) // 8, o + w * h), bitorder='little')[:w * h] * 255
    elif abits == 0:
        px[:, 3] = 255
    else:
        raise ValueError(f'alpha bits {abits}')
    return Image.fromarray(px.reshape(h, w, 4), 'RGBA'), 'palette'


def art():
    refs = collections.defaultdict(set)  # lowercase file name without extension -> who uses it

    def note(path, who):
        refs[re.sub(r'\.\w{3}$', '', path.replace('/', '\\').split('\\')[-1].lower())].add(who)

    for kind in KINDS:
        for oid, e in load(f'{kind}.json').items():
            for k, v in e['fields'].items():
                if isinstance(v, str) and ('\\' in v or re.search(r'\.(blp|tga|mdl|mdx|wav|mp3)', v, re.I)):
                    for p in v.split(','):
                        note(p.strip(), f'{kind}:{oid}:{k}')
    for i, line in enumerate(rd('war3map.j').decode('utf8', 'replace').split('\n'), 1):
        for s in re.findall(r'"([^"]*\.(?:blp|tga|mdl|mdx|wav|mp3|ogg|toc|fdf))"', line, re.I):
            note(s.replace('\\\\', '\\'), f'jass:{i}')
    models = {}
    for f in map_files():
        low = f.lower()
        if low.endswith(('.mdx', '.mdl')):
            b = rd(f)
            tex = sorted({t.decode('latin1') for t in re.findall(rb'[\w\\/ .()-]+\.(?:blp|tga|mdx)', b, re.I)})
            seq = []
            p = b.find(b'SEQS')
            if p > 0:
                n, = struct.unpack_from('<i', b, p + 4)
                seq = [b[q:q + 80].split(b'\0')[0].decode('latin1') for q in range(p + 8, p + 8 + n, 132)]
            models[f] = {'bytes': len(b), 'textures': tex, 'animations': seq}
            for t in tex:
                note(t, f'model:{f}')
        elif low.endswith(('.fdf', '.toc', '.txt')):
            for t in re.findall(r'[\w\\/.-]+\.(?:blp|tga|fdf|mdx|mdl)|=([\w\\/]+\\[\w\\/.]+)|"([\w\\/]+\\[\w\\/.]+)"', rd(f).decode('utf8', 'replace')):
                for x in t:
                    if x:
                        note(x, f'ui:{f}')
            for t in re.findall(r'[\w\\/.-]+\.(?:blp|tga|fdf|mdx|mdl)', rd(f).decode('utf8', 'replace'), re.I):
                note(t, f'ui:{f}')
    prefixes = collections.defaultdict(set)  # "…\\QuickGearNumber" + I2S(n)
    for i, line in enumerate(rd('war3map.j').decode('utf8', 'replace').split('\n'), 1):
        for t in re.findall(r'"([^"]*\\[^"\\.]+)" *\+', line):
            prefixes[re.sub(r'\d+$', '', t.split('\\')[-1].lower())].add(f'jass:{i}')
    imgs, errors = {}, {}
    for f in sorted(map_files()):
        low = f.lower()
        if not low.endswith(('.blp', '.tga')):
            continue
        b = rd(f)
        try:
            im, enc = decode_blp(b) if low.endswith('.blp') else (Image.open(io.BytesIO(b)).convert('RGBA'), 'tga')
        except Exception as ex:  # reported in the manifest and by coverage, never skipped silently
            errors[f] = repr(ex)
            continue
        dst = os.path.join(OUT, 'art', f + '.png')
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        im.save(dst)
        stem = re.sub(r'\.\w{3}$', '', os.path.basename(low))
        used = sorted(refs.get(stem, ()) or [f'numbered:{u}' for u in prefixes.get(re.sub(r'\d+$', '', stem), ())])
        if not used and stem.startswith('dis'):
            used = [f'disabled-of:{u}' for u in sorted(refs.get(stem[3:], ()))]
        kind = ('icon' if re.match(r'(dis|pas|atc)*btn', stem) or 'commandbuttons' in low else
                'ui' if low.startswith(('ui/', 'bagui/', 'travelui/')) else
                'pathing' if low.startswith('pathtextures') else
                'map' if stem in ('war3mapmap', 'war3mappreview') else 'texture')
        imgs[f] = {'png': f'art/{f}.png', 'kind': kind, 'size': im.size, 'enc': enc,
                   'sha1': hashlib.sha1(im.tobytes()).hexdigest()[:12], 'used_by': used}
    audio = {f: {'bytes': os.path.getsize(os.path.join(EXT, f)), 'used_by': sorted(refs.get(re.sub(r'\.\w{3}$', '', os.path.basename(f).lower()), ()))}
             for f in map_files() if f.lower().endswith(('.mp3', '.wav', '.ogg'))}
    save('assets.json', {'version': VERSION, 'images': imgs, 'errors': errors, 'models': models, 'audio': audio})
    print('images', len(imgs), 'errors', len(errors), 'no reference found', sum(not i['used_by'] for i in imgs.values()),
          collections.Counter(i['kind'] for i in imgs.values()), 'models', len(models), 'audio', len(audio))


# ---------------------------------------------------------------- world
def world():
    d = rd('war3map.w3e')
    ver, = struct.unpack_from('<i', d, 4)
    assert ver == 12, ver
    p = 13
    pals = []
    for _ in range(2):
        n, = struct.unpack_from('<i', d, p)
        pals.append([d[p + 4 + 4 * i:p + 8 + 4 * i].decode() for i in range(n)])
        p += 4 + 4 * n
    w, h, ox, oy = struct.unpack_from('<iiff', d, p)
    p += 16
    assert len(d) - p == w * h * 8, 'w3e v12 point size'
    a = np.frombuffer(d, np.dtype([('h', '<u2'), ('w', '<u2'), ('t', '<u2'), ('v', 'u1'), ('c', 'u1')]), w * h, p).reshape(h, w)
    layer = (a['c'] & 15).astype(int)
    z = (a['h'].astype(int) - 8192 + (layer - 2) * 512) / 4
    wz = ((a['w'] & 0x3fff).astype(int) - 8192) / 4 - 89.6
    tex = a['t'] & 0x3f
    water = ((a['t'] & 0x100) > 0) & (wz > z)
    # Stock tile textures are not in the map: take each tile's median colour from the map's own minimap (dry cells only).
    mini = decode_blp(rd('war3mapMap.blp'))[0].convert('RGB').resize((w, h), Image.BILINEAR)
    mini = np.asarray(mini, float)[::-1]
    pal = np.array([np.median(mini[(tex == i) & ~water], axis=0) if ((tex == i) & ~water).any() else (90, 90, 90) for i in range(len(pals[0]))])
    col = pal[np.minimum(tex, len(pals[0]) - 1)]
    gy, gx = np.gradient(z, 128)
    shade = np.clip(1 + (gx - gy) * .45, .45, 1.5)[..., None]
    rgb = np.clip(col * shade * (0.85 + np.clip(z, -300, 1200)[..., None] / 4000), 0, 255)
    depth = np.clip((wz - z) / 250, .35, .9)[..., None]
    rgb = np.where(water[..., None], rgb * (1 - depth) + np.array([32, 74, 120]) * depth, rgb)
    S = 16  # px per 128-unit cell
    im = Image.fromarray(rgb[::-1].astype(np.uint8)).resize(((w - 1) * S, (h - 1) * S), Image.BICUBIC)
    im.save(os.path.join(OUT, 'terrain.png'))

    def px(x, y):
        return (x - ox) / 128 * S, im.height - (y - oy) / 128 * S

    # placed units (war3mapUnits.doo v13): id, variation, xyz, facing, scale, skin, then stats and lists
    units_db, items_db = load('units.json'), load('items.json')
    d = rd('war3mapUnits.doo')
    ver, sub, n = struct.unpack_from('<iii', d, 4)
    assert (ver, sub) == (13, 11), (ver, sub)
    p, placed = 16, []
    for _ in range(n):
        tid = d[p:p + 4].decode('latin1')
        x, y, zz, rot = struct.unpack_from('<4f', d, p + 8)
        q = p + 45
        player, = struct.unpack_from('<i', d, q); q += 6
        hp, mp, table, nsets = struct.unpack_from('<4i', d, q); q += 16
        drops = []
        for _s in range(nsets):
            k, = struct.unpack_from('<i', d, q); q += 4
            drops.append([(d[q + 8 * i:q + 8 * i + 4].decode('latin1'), struct.unpack_from('<i', d, q + 8 * i + 4)[0]) for i in range(k)])
            q += 8 * k
        gold, acq, lvl, st, ag, it, ninv = struct.unpack_from('<if5i', d, q); q += 28
        inv = [d[q + 8 * i + 4:q + 8 * i + 8].decode('latin1') for i in range(ninv)]; q += 8 * ninv
        nab, = struct.unpack_from('<i', d, q); q += 4
        ab = [{'id': d[q + 12 * i:q + 12 * i + 4].decode('latin1'), 'level': struct.unpack_from('<i', d, q + 12 * i + 8)[0]} for i in range(nab)]; q += 12 * nab
        # the tail (random-unit flag, colour, waygate, creation number + v13 extras) is fixed at 40 bytes for flag 0/1
        cre, = struct.unpack_from('<i', d, q + 16)
        rec = {'type': tid, 'name': (units_db.get(tid) or {}).get('name'), 'n': cre, 'x': round(x), 'y': round(y), 'facing': round(rot, 2), 'player': player}
        if tid != 'sloc':
            rec['level'] = lvl
        for k, v in (('inventory', [{'id': i, 'name': (items_db.get(i) or {}).get('name')} for i in inv if i.strip('\0')]), ('abilities', ab), ('drops', drops)):
            if v:
                rec[k] = v
        placed.append(rec)
        p = q + 32
        if _ < n - 1:
            assert d[p + 36:p + 40].isalnum(), f'units.doo desync at {p}, record {_} {tid}'
    assert p == len(d), f'units.doo: {len(d) - p} bytes left'
    save('placed-units.json', placed)

    d = rd('war3map.doo')
    ver, sub, n = struct.unpack_from('<iii', d, 4)
    p, dood = 16, collections.defaultdict(list)
    ends = [m for m in range(16, len(d) - 40) if d[m:m + 4] == d[m + 36:m + 40] and d[m:m + 4].isalnum()]
    assert len(ends) == n, (len(ends), n)
    for p in ends:
        x, y = struct.unpack_from('<2f', d, p + 8)
        dood[d[p:p + 4].decode()].append([round(x), round(y)])
    save('placed-doodads.json', dood)

    regions = {}
    j = rd('war3map.j').decode('utf8', 'replace')
    for m in re.finditer(r'set gg_rct_(\w+)=Rect\(([^)]*)\)', j):
        regions[m[1]] = {'rect': [float(v.replace(' ', '')) for v in m[2].split(',')], 'used_in': []}
    fn = None
    for line in j.split('\n'):
        m = re.match(r'function (\w+)', line)
        if m:
            fn = m[1]
        if fn and fn != 'CreateRegions':
            for r in re.findall(r'gg_rct_(\w+)', line):
                if r in regions and fn not in regions[r]['used_in']:
                    regions[r]['used_in'].append(fn)
    save('regions.json', regions)
    save('terrain.json', {'src': 'war3map.w3e', 'bounds': [ox, oy, ox + (w - 1) * 128, oy + (h - 1) * 128], 'px_per_cell': S,
                          'ground_tiles': {t: int((tex == i).sum()) for i, t in enumerate(pals[0])}, 'cliff_tiles': pals[1],
                          'water_cells': int(water.sum()), 'note': 'tile colours = median minimap colour per tile; stock tile textures are not in the map'})
    dr = ImageDraw.Draw(im)
    for t, pts in dood.items():
        for x, y in pts:
            X, Y = px(x, y)
            dr.ellipse((X - 2, Y - 2, X + 2, Y + 2), fill=(36, 62, 26))
    for u in placed:
        X, Y = px(u['x'], u['y'])
        c = {24: (230, 60, 50), 27: (250, 220, 90)}.get(u['player'], (90, 180, 255))
        dr.ellipse((X - 6, Y - 6, X + 6, Y + 6), fill=c, outline=(0, 0, 0))
    im.save(os.path.join(OUT, 'map-units.png'))
    print('terrain', w, h, 'placed', len(placed), collections.Counter(u['player'] for u in placed).most_common(5),
          'with drops', sum('drops' in u for u in placed), 'doodads', n, 'types', len(dood), 'regions', len(regions))


# ---------------------------------------------------------------- script
def jint(s):
    s = s.strip()
    if re.fullmatch(r"'.'", s):
        return ord(s[1])
    try:
        return int(s[1:], 16) if s.startswith('$') else int(s)
    except ValueError:
        return s


def script():
    names = {}
    for k in ('units', 'items'):
        names.update({i: e['name'] for i, e in load(f'{k}.json').items()})
    pos = {f"{u['type']}_{u['n']:04d}": u for u in load('placed-units.json')}
    lines = rd('war3map.j').decode('utf8', 'replace').split('\n')
    grants, stock, dist, text, cmds = [], [], collections.defaultdict(list), [], []
    trig_ev, trig_act, handlers = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list)
    fn, conds, local, group, crate = None, [], 0, 0, None
    for i, L in enumerate(lines, 1):
        s = L.strip()
        m = re.match(r'function (\w+) takes', s)
        if m:
            fn, conds, group = m[1], [], 0
            continue
        if s == 'endfunction':
            fn = None
            continue
        if not fn:
            continue
        if s.startswith('if '):
            conds.append(re.sub(r'^if\s*\(?|\)?\s*then.*$', '', s).strip())
        elif s.startswith('elseif'):
            conds and conds.__setitem__(-1, 'else if ' + re.sub(r'^elseif\s*|\s*then.*$', '', s))
        elif s == 'else':
            conds and conds.__setitem__(-1, 'NOT ' + conds[-1])
        elif s.startswith('endif'):
            conds and conds.pop()
        code = s.split(' // ')[0]
        m = re.match(r"set (d|gg_dest_\w+)=CreateDestructable\(" + RAW + r', *([^,]+), *([^,]+),', code)
        if m:
            crate = {'destructible': m[2], 'name': f'destructible {m[2]}', 'x': round(float(m[3].replace(' ', ''))), 'y': round(float(m[4].replace(' ', '')))}
        if 'CreateTrigger()' in code:
            local += 1
        m = re.search(r'TriggerRegister(\w+)\((\w+), *(.*)\)$', code)
        if m:
            key = m[2] if m[2].startswith('gg_trg') else f'{m[2]}#{local}'
            trig_ev[key].append((m[1], m[3], crate if m[1] == 'DeathEvent' and m[3] == 'd' else None))
            c = re.search(r'ChatEvent\w*\(.*?"([^"]+)"', code)
            if c:
                cmds.append({'command': c[1], 'trigger': key, 'src': f'{fn}:{i}'})
        m = re.search(r'TriggerAddAction\((\w+), *function (\w+)\)', code)
        if m:
            key = m[1] if m[1].startswith('gg_trg') else f'{m[1]}#{local}'
            trig_act[key].append(m[2])
        if 'RandomDistReset' in code:
            group += 1
        m = re.search(r'RandomDistAddItem\((.+?), *([^,()]+)\)', code)
        if m:
            r = re.fullmatch(RAW, m[1].strip())
            dist[fn, group].append((r[1] if r else m[1].strip(), jint(m[2]), i, list(conds)))
        for r in re.finditer(r'\b(CreateItem\w*|UnitAddItemById\w*|AddItemToStock\w*|AddItemToAllStock\w*)\( *' + RAW + '(.*)', code):
            rec = {'item': r[2], 'name': names.get(r[2]), 'src': f'{fn}:{i}', 'fn': fn}
            if conds:
                rec['if'] = list(conds)
            if 'Stock' in r[1]:
                u = re.search(r'gg_unit_(\w+)', r[3])
                rec['shop'] = u[1] if u else r[3].strip(', )')
                if u and u[1] in pos:
                    rec['shop_name'] = pos[u[1]]['name']
                stock.append(rec)
            else:
                grants.append(rec)
        for r in re.finditer(r'\bUnitAddItemById\w*\([^,]+, *' + RAW, code):
            grants.append({'item': r[1], 'name': names.get(r[1]), 'src': f'{fn}:{i}', 'fn': fn, **({'if': list(conds)} if conds else {})})
        if re.search(r'DisplayT|Transmission|QuestMessage|Dialog|TextTag|Quest_|SetText', code):
            for t in re.findall(r'"((?:[^"\\]|\\.)*)"', code):
                t = plain(t.replace('\\"', '"'))
                if len(t.split()) >= 3:
                    text.append({'text': t, 'src': f'{fn}:{i}'})
    for k, acts in trig_act.items():
        for a in acts:
            handlers[a] += trig_ev.get(k, [])

    def who(fn):
        out = []
        for ev, args, box in handlers.get(fn, ()):
            if box and box not in out:
                out.append(box)
            u = re.search(r'gg_unit_(\w+)', args)
            dest = re.search(r'gg_dest_(\w+)', args)
            if dest and ev == 'DeathEvent':
                out.append({'destructible': dest[1], 'name': f'destructible {dest[1]}'})
            if u and 'EVENT_UNIT_DEATH' in args:
                q = pos.get(u[1])
                e = {'unit': u[1], 'name': (q or {}).get('name') or names.get(u[1][:4])}
                if q:
                    e.update(x=q['x'], y=q['y'], level=q.get('level'))
                if e not in out:
                    out.append(e)
        return out

    tables = {}
    for (f, g), rows in dist.items():
        tot = sum(w for _, w, _, _ in rows if isinstance(w, int))
        t = tables.setdefault(f, {'killed': who(f), 'rolls': []})
        merged = collections.OrderedDict()
        for it, w, ln, cs in rows:
            merged.setdefault((it, tuple(cs[1:])), [0, ln])
            if isinstance(w, int):
                merged[it, tuple(cs[1:])][0] += w
        t['rolls'].append([{'item': None if it.replace(' ', '') == '-1' else it, 'name': names.get(it), 'weight': v[0],
                            'pct': round(100 * v[0] / tot, 2) if tot else None, 'src': f'{f}:{v[1]}'} for (it, _), v in merged.items()])
    for r in grants:
        k = who(r['fn'])
        if k:
            r['killed'] = k
        del r['fn']
    for r in stock:
        del r['fn']
    save('loot-tables.json', tables)
    save('item-grants.json', grants)
    save('shop-stock.json', stock)
    save('script-text.json', text)
    save('commands.json', cmds)
    by_item = collections.defaultdict(list)
    for f, t in tables.items():
        for roll in t['rolls']:
            for e in roll:
                if e['item']:
                    by_item[e['item']].append({'how': 'loot', 'pct': e['pct'], 'from': sorted({k['name'] or k.get('unit') for k in t['killed']}), 'src': e['src']})
    for r in grants:
        by_item[r['item']].append({'how': 'script', 'if': r.get('if'), 'from': sorted({k['name'] or k.get('unit') for k in r.get('killed', ())}), 'src': r['src']})
    for r in stock:
        by_item[r['item']].append({'how': 'shop', 'from': [r.get('shop_name') or r['shop']], 'src': r['src']})
    for uid, u in load('units.json').items():
        for fld in ('usei', 'umki'):
            for it in str(u['fields'].get(fld, '')).split(','):
                if len(it) == 4:
                    by_item[it].append({'how': 'shop', 'from': [u['name'] or uid], 'src': f'units.json:{uid}:{fld}'})
    save('item-sources.json', {i: {'name': names.get(i), 'sources': v} for i, v in sorted(by_item.items())})
    print('loot tables', len(tables), 'bound to a unit', sum(bool(t['killed']) for t in tables.values()), 'grants', len(grants),
          'with killer', sum('killed' in g for g in grants), 'stock', len(stock), 'text', len(text), 'commands', len(cmds), 'items with a source', len(by_item))


# ---------------------------------------------------------------- monsters
TABLES = {'udg_DropItemIdTable': 0, 'udg_ItemIdTable': 1000, 'udg_LevelItemIdTable': 2000}  # Item_IdFromIndex offsets


def monsters():
    """udg_MonsterDataHash: per monster type, slot 1 = species index, slots 2-4 = drop table indexes (Item_IdFromIndex).

    Trig_Loot_MonsterDrop: 20-sided roll <= chance drops (4 = 20%; +4 Eternity Mode, +2 Thievery, +4 Treasure Hunter,
    +2/+2 titles 45/47), then a second d20 picks slot 2 (1-13), 3 (14-18) or 4 (19-20). Slot 4 is also what Bribe gives.
    """
    units, items = load('units.json'), load('items.json')
    lines = rd('war3map.j').decode('utf8', 'replace').split('\n')
    table, other, cur, fn, out = {}, collections.defaultdict(list), None, None, {}
    for i, L in enumerate(lines, 1):
        code = L.strip().split(' // ')[0]
        m = re.match(r'function (\w+) takes', code)
        fn = m[1] if m else fn
        m = re.match(r"set (udg_\w+)\[([^\]]+)\]=" + RAW + '$', code)
        if m:
            idx = jint(m[2])
            if m[1] in TABLES:
                # the level table is reassigned by a later game mode; keep the startup values
                if m[1] != 'udg_LevelItemIdTable' or fn.startswith('Trig_MonsterData_Init'):
                    table[TABLES[m[1]] + idx] = m[3]
            elif m[3] in items:
                other[m[1]].append({'index': idx, 'item': m[3], 'name': items[m[3]]['name'], 'src': f'{fn}:{i}'})
        m = re.match(r'set udg_MonsterTypeID=' + RAW, code)
        if m and fn.startswith('Trig_MonsterData_Init'):
            cur = m[1]
        m = re.match(r'call Save(Integer|Boolean)BJ\((.+?), *(\d), l_tempInteger, udg_MonsterDataHash\)', code)
        if m and cur:
            e = out.setdefault(cur, {'name': (units.get(cur) or {}).get('name'), 'src': f'{fn}:{i}', 'slots': {}})
            if m[1] == 'Integer':
                e['slots'][m[3]] = jint(m[2])
    pct = {'2': 65, '3': 25, '4': 10}
    lost = 0
    for uid, e in out.items():
        sl = e.pop('slots')
        e['species'] = sl.get('1')
        f = (units.get(uid) or {}).get('fields', {})
        e['level'] = f.get('ulev')
        e['drops'] = []
        for k, share in pct.items():
            if sl.get(k):
                it = table.get(sl[k])
                lost += it is None
                e['drops'].append({'item': it, 'name': (items.get(it) or {}).get('name'), 'slot': int(k), 'share_pct': share,
                                   'base_kill_pct': round(.2 * share, 2), **({'bribe': True} if k == '4' else {})})
    save('monsters.json', out)
    save('item-tables.json', other)
    src = load('item-sources.json')
    for uid, e in out.items():
        for d in e['drops']:
            if d['item']:
                src.setdefault(d['item'], {'name': d['name'], 'sources': []})['sources'].append(
                    {'how': 'monster', 'pct': d['base_kill_pct'], 'from': [e['name'] or uid], 'src': e['src']})
    for t, rows in other.items():
        for r in rows:
            src.setdefault(r['item'], {'name': r['name'], 'sources': []})['sources'].append({'how': f'table {t[4:]}[{r["index"]}]', 'from': [], 'src': r['src']})
    save('item-sources.json', src)
    save('constants.json', {f: {sec: dict(x.split('=', 1) for x in body.strip().splitlines() if '=' in x) for sec, body in
                                re.findall(r'\[(\w+)\]\s*\n(.*?)(?=\n\[|\Z)', rd(f).decode('utf-8-sig').replace('\r', ''), re.S)}
                            for f in ('war3mapMisc.txt', 'war3mapSkin.txt', 'Units/CommandFunc.txt')})
    print('monsters', len(out), 'drops', sum(len(e['drops']) for e in out.values()), 'unresolved', lost, 'other tables', {k[4:]: len(v) for k, v in other.items()})


# ---------------------------------------------------------------- coverage
HANDLED = {
    'war3map.wts': 'objects', 'war3map.j': 'script (loot, grants, shops, text, commands, regions)', 'war3map.w3e': 'terrain', 'war3map.doo': 'placed-doodads',
    'war3mapUnits.doo': 'placed-units', 'war3map.w3r': 'regions (from war3map.j; region weather/ambient not read)',
    'war3mapMisc.txt': 'constants', 'war3mapSkin.txt': 'constants', 'Units/CommandFunc.txt': 'constants',
}
SKIP = {
    'war3map.wct': 'editor copy of the script', 'war3map.wtg': 'editor trigger tree', 'war3map.shd': 'baked shadows', 'war3map.imp': 'import list',
    '(listfile)': 'archive index', '(attributes)': 'archive checksums', 'war3map.w3grp': 'empty', 'war3map.w3l': 'empty', 'conversation.json': 'empty',
    'war3mapExtra.txt': 'editor flag', 'war3map.wpm': 'pathing grid', 'war3map.w3c': 'cutscene cameras', 'war3map.mmp': 'minimap start markers',
    'war3map.w3i': 'lobby info; map name/description are in war3map.wts',
}


def coverage():
    A = load('assets.json')
    rows = {}
    for f in map_files():
        k = ('objects' if re.match(r'war3map(Skin)?\.w3[utahbdq]$', f) else
             'art' if f in A['images'] else 'model manifest (geometry not rendered)' if f in A['models'] else 'audio manifest' if f in A['audio'] else HANDLED.get(f))
        rows[f] = {'status': 'done', 'by': k} if k else {'status': 'skipped', 'why': SKIP[f]} if f in SKIP else {'status': 'skipped', 'why': 'custom UI frame layout'} if f.endswith(('.fdf', '.toc')) else {'status': 'unhandled'}
    db = {k: load(f'{k}.json') for k in KINDS}
    placed, src = load('placed-units.json'), load('item-sources.json')
    wiki = open(os.path.join(ROOT, 'data', 'fferpg-wiki.md'), encoding='utf8').read().lower()
    recipes = json.load(open(os.path.join(ROOT, 'data', 'crafting.json')))
    crafted = set(re.findall(r'"result": "(\w{4})"', json.dumps(recipes)))
    named = {k: {i: e['name'] for i, e in v.items() if e['name']} for k, v in db.items()}
    sourced = {named['items'].get(i) for i in {*src, *crafted}}  # the map keeps several ids per item (gear copies f0xx/q0xx, BAZAAR shop copies)
    dangling = collections.Counter()
    for u in db['units'].values():
        for a in str(u['fields'].get('uabi', '')).split(','):
            if len(a) == 4 and a not in db['abilities']:
                dangling[a] += 1
    rep = {
        'version': VERSION, 'files': dict(collections.Counter(r['status'] for r in rows.values())),
        'unhandled': sorted(f for f, r in rows.items() if r['status'] == 'unhandled'),
        'objects': {k: {'total': len(v), 'named': len(named[k]), 'name_not_on_wiki': sum(n.lower() not in wiki for n in named[k].values())} for k, v in db.items()},
        'items_without_source': {i: n for i, n in named['items'].items() if n not in sourced and re.sub(r'^BAZAAR ', '', n) not in sourced},
        'placed_units_without_name': sorted({u['type'] for u in placed if not u['name'] and u['type'] != 'sloc'}),
        'unit_abilities_not_in_map(stock)': dict(dangling),
        'images_without_reference': sorted(f for f, i in A['images'].items() if not i['used_by'] and i['kind'] != 'map'),
        'all_files': rows,
    }
    save('coverage.json', rep)
    print(rep['files'], 'unhandled', rep['unhandled'])
    print(rep['objects'])
    print('items without source', len(rep['items_without_source']), 'unnamed placed types', len(rep['placed_units_without_name']),
          'stock abilities', len(dangling), 'images without ref', len(rep['images_without_reference']))


if __name__ == '__main__':
    steps = {f.__name__: f for f in (objects, art, world, script, monsters, coverage)}
    for s in sys.argv[1:] or steps:
        steps[s]()
