"""Where monsters and bosses appear -> data/wiki/spawns.json. Every entry keeps the war3map.j line it comes from.

zones : the 9 random-spawn zones (rects) of Trig_Zone_Spawn_System_SpawnZoneUnits.
units : unit id -> zones (chance by day / night), points (placed units, hunts, scripted spawns), arena teams.
unplaced : monsters of monsters.json without a position, with the reason.
Usage: python3 -I scripts/spawns.py
"""
import collections, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JASS = 'data/map/extract/war3map.j'

def rj(p):
    with open(os.path.join(ROOT, 'data', p)) as f:
        return json.load(f)

M, R, P = rj('wiki/monsters.json'), rj('wiki/regions.json'), rj('wiki/placed-units.json')
QUESTS, ABIL, UNITS = rj('quests.json')['quests'], rj('wiki/abilities.json'), rj('wiki/units.json')
with open(os.path.join(ROOT, JASS), encoding='utf8', errors='replace') as f:
    LINES = [''] + f.read().split('\n')
CODE = [l.split(' // ')[0].rstrip() for l in LINES]
FUNC = ['']
for l in LINES[1:]:
    m = re.match(r'function (\w+)', l)
    FUNC.append(m[1] if m else FUNC[-1])
PLACED = {f"{u['type']}_{u['n']:04d}": u for u in P}

# Names: the zone's loot essence (udg_ZoneEssenceItem) names 1, 2, 4 and 7; the rest from the rects' position and the wiki page "Locations".
ZONES = {1: 'Guardia Forest', 2: 'Barrens', 3: 'Central Islands', 4: 'Northern Mountains', 5: 'Galbados Highroad',
         6: 'Naga Islands', 7: 'Ancient Forest', 8: 'Icy Realm', 9: 'Dark Dragon Marsh'}
HELL = 10  # pool used for zone 8 while udg_HellSpawnsActive
HOSTILE = r'Player\(\$B\)'
# Allies, cinematics and preloading: not places where the monster is fought.
SKIP = re.compile(r'Preload|Arena_|KalmDefenders|Ending_|Trig_Cine_StoneBreaks|Debug|Cheat')

def num(s):
    s = s.strip().replace(' ', '')
    return int(s[1:], 16) if s.startswith('$') else float(s) if '.' in s else int(s)

def center(r):
    a, b, c, d = R[r]['rect']
    return (a + c) / 2, (b + d) / 2

def pools():
    """(row, zone) -> [(unit, weight, line, late)]; row 3 = day, 4 = night. Two rows can share one pool object."""
    start = next(i for i, l in enumerate(CODE) if l.startswith('function Trig_Spawn_Pools_Init_Actions'))
    out, cur = {}, None
    for i in range(start, len(CODE)):
        if CODE[i].startswith('endfunction'):
            break
        if 'l_pool=CreateUnitPool()' in CODE[i]:
            cur = []
        elif m := re.search(r"UnitPoolAddUnitType\(l_pool, '(\w{4})', ([\d.]+)\)", CODE[i]):
            cur.append((m[1], float(m[2]), i, False))
        elif m := re.search(r'SaveUnitPoolHandle\(udg_SpawnDataHash, (\d), (\S+), l_pool\)', CODE[i]):
            out[int(m[1]), num(m[2])] = cur
    start = next(i for i, l in enumerate(CODE) if l.startswith('function Trig_Zeromus_Death_UpgradeSpawnPools'))
    for i in range(start, len(CODE)):
        if CODE[i].startswith('endfunction'):
            break
        if m := re.search(r'LoadUnitPoolHandle\(udg_SpawnDataHash, (\d), (\S+)\)', CODE[i]):
            cur = out[int(m[1]), num(m[2])]
        elif m := re.search(r"UnitPoolAddUnitType\(l_pool, '(\w{4})', ([\d.]+)\)", CODE[i]):
            cur.append((m[1], float(m[2]), i, True))
    return out

def resolve(expr, line, depth=0):
    """Point expression -> ('zone', n) | ('point', x, y) | None; variables are followed up inside the same function."""
    expr = expr.strip()
    if depth > 4:
        return None
    if re.search(r'udg_SpawnRectHashRef', expr):
        m = re.search(r'\), (\d+), udg_SpawnRectHashRef', expr)
        return ('zone', int(m[1])) if m else None
    if m := re.search(r'(?:GetRectCenter|GetRandomLocInRect)\(gg_rct_(\w+)\)', expr):
        return ('point', *center(m[1])) if m[1] in R else None
    if m := re.match(r'OffsetLocation\((.+), ([-\d. ]+), ([-\d. ]+)\)$', expr):
        b = resolve(m[1], line, depth + 1)
        return ('point', b[1] + num(m[2]), b[2] + num(m[3])) if b and b[0] == 'point' else b
    if m := re.match(r'Loc_PolarOffset\((\w+)', expr):  # up to 512 units away in a run-time direction: keep the base
        return resolve(m[1], line, depth + 1)
    if m := re.match(r'GetUnitLoc\(gg_unit_(\w+)\)', expr):
        u = PLACED.get(m[1])
        return ('point', u['x'], u['y']) if u else None
    if re.match(r'\w+(\[\d+\])?$', expr):
        for i in range(line - 1, 0, -1):
            if CODE[i].startswith('function'):
                return None
            if CODE[i].strip().startswith(f'set {expr}='):
                return resolve(CODE[i].strip()[len(expr) + 5:], i, depth + 1)
    return None

def split_args(s):
    out, d, cur = [], 0, ''
    for c in s:
        if c == ',' and d == 0:
            out.append(cur)
            cur = ''
            continue
        d += (c in '([') - (c in ')]')
        if d < 0:
            break
        cur += c
    return out + [cur]

def main():
    units = collections.defaultdict(lambda: {'zones': [], 'points': [], 'arena': []})
    quest_types = {b['type'] for q in QUESTS for b in q['bosses']} - {'nmgv'}  # nmgv = Magic Vault, a building
    known = set(M) | quest_types

    rects = collections.defaultdict(list)
    for i, l in enumerate(CODE):
        if m := re.search(r'SaveRectHandle\(udg_SpawnRectHash, (\S+), \S+, gg_rct_(\w+)\)', l):
            rects[num(m[1])].append((R[m[2]]['rect'], i))
    assert sorted(rects) == sorted(ZONES), sorted(rects)
    zones = {z: {'name': n, 'rects': [r for r, _ in rects[z]], 'src': rects[z][0][1]} for z, n in ZONES.items()}

    # random spawns
    acc = {}
    for (row, z), pool in pools().items():
        zone, hell = (8, True) if z == HELL else (z, False)
        for late in (False, True):
            use = [p for p in pool if late or not p[3]]
            total = sum(p[1] for p in use)
            for u, w, i, is_late in use:
                if is_late != late or (u not in M and u not in UNITS):
                    continue
                e = acc.setdefault((u, zone, hell, late), {'zone': zone, 'src': i})
                e['day' if row == 3 else 'night'] = round(w / total * 100, 1)
                if hell or late:
                    e['when'] = 'hell' if hell else 'zeromus'
    for (u, *_), e in acc.items():
        units[u]['zones'].append(e)

    # one elemental per zone, replaced after its death
    for i, l in enumerate(CODE):
        if m := re.search(r"set udg_AreaSpawnUnit([AB])\[(\d)\]='(\w{4})'", l):
            z = int(m[2])
            when = 'hell' if m[3] == 'n0CL' else 'entite' if m[1] == 'B' else 'elemental'
            if not any(e['zone'] == z for e in units[m[3]]['zones']):
                units[m[3]]['zones'].append({'zone': z, 'when': when, 'src': i})

    # placed units
    place = {}
    for i, l in enumerate(CODE):
        if m := re.search(r"BlzCreateUnitWithSkin\(p, '(\w{4})', ([-\d. ]+), ([-\d. ]+),", l):
            place[m[1], round(num(m[2])), round(num(m[3]))] = i
    for u in P:
        if u['type'] in known:
            src = next((i for (t, x, y), i in place.items() if t == u['type'] and abs(x - u['x']) <= 1 and abs(y - u['y']) <= 1), None)
            assert src, u
            units[u['type']]['points'].append({'x': u['x'], 'y': u['y'], 'how': 'placed', 'src': src, 'ref': f"{u['type']}_{u['n']:04d}",
                                               **({'level': u['level']} if u.get('level', 0) > 1 else {}), **({} if u['player'] == 11 else {'neutral': True})})

    # hunts
    hunt = {}
    for i, l in enumerate(CODE):
        if m := re.search(r'SaveLocationHandleBJ\(GetRectCenter\(gg_rct_(\w+)\), 2, (\S+), udg_HuntData\)', l):
            hunt[num(m[2])] = (m[1], i)
        elif m := re.search(r"SaveStringBJ\(UnitId2StringBJ\('(\w{4})'\), 3, (\S+), udg_HuntData\)", l):
            r, src = hunt[num(m[2])]
            x, y = center(r)
            units[m[1]]['points'].append({'x': x, 'y': y, 'how': 'hunt', 'src': src})
    hunt_at = {'Trig_Hunt_Thextera_Escort_Actions': 1, 'Trig_Hunt_Parvati_Setup_Actions': 21}  # udg_TempPoint is the hunt's own point

    # scripted spawns
    unresolved = collections.defaultdict(list)
    for i, l in enumerate(CODE):
        m = re.search(r"CreateNUnitsAtLoc(?:FacingLocBJ)?\((.*)", l)
        if m:
            a = split_args(m[1])
            t = re.match(r"\s*'(\w{4})'", a[1])
            if not t or t[1] not in known or SKIP.search(FUNC[i]):
                continue
            wild = t[1] in M and M[t[1]]['name'] == 'Chocobo'
            if not wild and not re.search(HOSTILE, a[2]):
                continue
            if FUNC[i] in hunt_at:
                x, y = center(hunt[hunt_at[FUNC[i]]][0])
                got = ('point', x, y)
            else:
                got = resolve(a[3], i)
            fn = re.sub(r'^Trig_|_Actions$', '', FUNC[i])
            if not got:
                unresolved[t[1]].append((i, fn))
            elif got[0] == 'zone':
                if not any(e['zone'] == got[1] for e in units[t[1]]['zones']):
                    units[t[1]]['zones'].append({'zone': got[1], 'when': 'wild' if wild else 'quest', 'fn': fn, 'src': i})
            elif not any(abs(p['x'] - got[1]) + abs(p['y'] - got[2]) < 900 for p in units[t[1]]['points']):
                lv = next((int(k[1]) for j in range(i + 1, i + 5) if (k := re.search(r'SetHeroLevel\w*\(\w+\(\), (\d+),', CODE[j]))), None)
                units[t[1]]['points'].append({'x': round(got[1]), 'y': round(got[2]), 'how': 'script', 'fn': fn, 'src': i, **({'level': lv} if lv else {})})

    # quest bosses the script moves far from where they were placed (resets after a fight are left out), and those hidden until a quest
    for i, l in enumerate(CODE):
        if m := re.search(r'SetUnitPositionLoc\w*\(gg_unit_((\w{4})_\d+), (.*)', l):
            u, got = PLACED.get(m[1]), resolve(split_args(m[3])[0], i)
            if u and m[2] in known and got and got[0] == 'point' and not re.search(r'Fail|Complete|Defeat', FUNC[i]) \
                    and all(abs(p['x'] - got[1]) + abs(p['y'] - got[2]) > 900 for p in units[m[2]]['points']):
                units[m[2]]['points'].append({'x': round(got[1]), 'y': round(got[2]), 'how': 'moved', 'fn': re.sub(r'^Trig_|_Actions$', '', FUNC[i]), 'src': i})
        elif m := re.search(r'ShowUnitHide\(gg_unit_(\w{4})_\d+\)', l):
            if m[1] in known and re.search(r'Init|Setup|Prepare|Hide', FUNC[i]):
                units[m[1]]['hidden'] = i

    def line(fn, text):
        return next(i for i, l in enumerate(CODE) if FUNC[i] == fn and text in l)

    # Points a variable carries across functions, or relative to a unit: checked by hand, the line must still exist.
    def manual(u, xy, fn, text, **kw):
        units[u]['points'].append({'x': round(xy[0]), 'y': round(xy[1]), 'how': 'script', 'fn': re.sub(r'^Trig_|_Actions$', '', fn), 'src': line(fn, text), **kw})
    at = lambda ref: (PLACED[ref]['x'], PLACED[ref]['y'])
    manual('u003', at('u002_0196'), 'Trig_MysteriousCurse_AttackAdria_Actions', "ReplaceUnitBJ(gg_unit_u002_0196, 'u003'")
    manual('h00U', at('u001_0195'), 'Trig_MysteriousCurse_LinkRestored_Actions', "ReplaceUnitBJ(gg_unit_u001_0195, 'h00U'")
    manual('u005', at('u002_0196'), 'Trig_MysteriousCurse_BabaYagaAppears_Actions', "'u005'", approx=True)
    manual('E00K', at('n034_0109'), 'Trig_AlmightyShinra_Cinematic_Actions', "'E00K'")
    manual('Uear', center('574'), 'Trig_Boss_Hashmalum_Death_Final_Actions', 'gg_rct_574')
    manual('Uear', center('582'), 'Trig_Cine_Belias_Gafgarion_Actions', 'gg_rct_582')
    z = [i for i, l in enumerate(CODE) if 'set udg_NightmareZone=GetRandomInt(2, 9)' in l][0]
    units['U01U']['zones'] = [{'zone': n, 'when': 'nightmare', 'src': z} for n in ZONES]
    units['U01S']['zones'] = [{'zone': n, 'when': 'nightmare', 'src': z} for n in ZONES]
    i = line('C97_SplitDeath', "childRaw='nhyh'")
    for parent, child in (('nahy', 'nhyd'), ('nhyd', 'nhyh')):
        for e in units[parent]['zones']:
            if not any(c['zone'] == e['zone'] for c in units[child]['zones']):
                units[child]['zones'].append({'zone': e['zone'], 'when': 'split', 'src': i})

    # summoned by another monster's ability: same places as the summoner
    summon = {}
    for a, o in ABIL.items():
        for u in M:
            if not units[u]['zones'] and not units[u]['points'] and re.search(rf'\b{u}\b', json.dumps(o['fields'])):
                who = [x for x in units if x in UNITS and units[x]['points'] and re.search(rf'\b{a}\b', json.dumps(UNITS[x]['fields']))]
                who += [t for t in units for l in CODE if units[t]['points'] and f"'{a}'" in l and re.search(rf'gg_unit_{t}_\d+', l) and t not in who]
                summon[u] = (a, sorted(set(who)))
                for w in sorted(set(who)):
                    units[u]['points'] += [{**p, 'how': 'summon', 'by': w} for p in units[w]['points']]

    # arena teams
    typ, team, name, src = {}, collections.defaultdict(set), {}, {}
    for i, l in enumerate(CODE):
        if m := re.search(r"set udg_ArenaMonsterType\[(\S+?|'.')\]='(\w{4})'", l):
            typ[ord(m[1][1]) if m[1][0] == "'" else num(m[1])] = m[2]
        elif m := re.search(r'SaveStringBJ\("([^"]*)", 1, (\S+), udg_GameStateHash\)', l):
            k = ord(m[2][1]) if m[2][0] == "'" else num(m[2])
            name.setdefault(k, m[1])
        elif m := re.search(r"SaveIntegerBJ\(\( (\S+) \+ LoadIntegerBJ\(2, 0, udg_GameStateHash\) \), (\S+), (\S+), udg_GameStateHash\)", l):
            v, k, t = (ord(x[1]) if x[0] == "'" else num(x) for x in m.groups())
            if 7 <= k <= 19:
                team[t].add(v)
                src.setdefault(t, i)
    for t, vs in team.items():
        for v in vs:
            if typ.get(v) in known and t in name:
                units[typ[v]]['arena'].append({'team': name[t], 'src': src[t]})
    arena = {'name': 'Battle Arena', 'rects': [R['044']['rect'], R['045']['rect']], 'src': next(i for i, l in enumerate(CODE) if 'udg_ArenaSpawnLoc=GetRectCenter(gg_rct_045)' in l)}

    # quest modules whose code uses the unit: 5+ lines, or creates it there, or the only quest that does (for bosses quests.json has no quest for)
    mod, lib, seen, made = {q['module']: q['id'] for q in QUESTS}, '', collections.defaultdict(collections.Counter), set()
    for i, l in enumerate(LINES):
        if m := re.match(r'//library (\w+)( ends)?', l):
            lib = '' if m[2] else m[1]
        if lib in mod:
            for u in {x or y for x, y in re.findall(r"gg_unit_(\w{4})_\d+|'(\w{4})'", CODE[i])} & set(units):
                seen[u][mod[lib]] += 1
                if re.search(rf"Create\w*Unit\w*\(.*'{u}'", CODE[i]):
                    made.add((u, mod[lib]))
    for u, c in seen.items():
        units[u]['quests'] = [q for q, n in c.most_common() if n >= 5 or len(c) == 1 or (u, q) in made]

    # why the rest has no place
    unplaced = {}
    fish = {m[1]: i for i, l in enumerate(CODE) if (m := re.search(r"set udg_FishMonster\[\d\]='(\w{4})'", l))}
    for u in list(M):
        e = units[u]
        if e['zones'] or e['points'] or e['arena']:
            continue
        if u in fish:
            unplaced[u] = {'why': 'fish', 'src': fish[u]}
        elif unresolved.get(u):
            unplaced[u] = {'why': 'unresolved', 'src': unresolved[u][0][0]}
        elif u in typ.values():
            unplaced[u] = {'why': 'arena-unused', 'src': next(i for i, l in enumerate(CODE) if 'udg_ArenaMonsterType[' in l and f"='{u}'" in l)}
        else:
            unplaced[u] = {'why': 'never-created', 'src': int(M[u]['src'].split(':')[1])}
    for u in fish:
        units[u]['fish'] = fish[u]
    out = {'src': JASS, 'zones': zones, 'arena': arena, 'units': {u: {k: v for k, v in e.items() if v} for u, e in units.items() if any(e.values())}, 'unplaced': unplaced}
    with open(os.path.join(ROOT, 'data/wiki/spawns.json'), 'w') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    here = lambda k: sum(1 for u in M if units[u][k])
    print('monsters', len(M), 'zones', here('zones'), 'points', here('points'), 'arena', here('arena'), 'arena only', sum(1 for u in M if units[u]['arena'] and not units[u]['zones'] and not units[u]['points']))
    print('summon', summon)
    print('unresolved', {u: v for u, v in unresolved.items()})
    print('unplaced', len(unplaced), {u: (M[u]['name'], e['why']) for u, e in unplaced.items()})
    print('quest types without a place', [t for t in quest_types if not any(units[t].values())])

if __name__ == '__main__':
    main()
