"""Build data/crafting.json (item -> made from) + data/crafting-reverse.json (item -> used in) from an FFERPG map.

Usage: python3 -I scripts/build_crafting.py data/map/FFERPG-0.9.8.0.w3x
Extracts the map into data/map/extract (mpq.py), then reads:
  war3mapSkin.w3t + war3map.wts  item names / tooltips
  war3map.w3t                    item class, level, "life" (tier), gold cost
  war3map.w3u / war3mapSkin.w3u  shop sell lists, unit names
  war3map.j                      recipe tables and crafting triggers (decompiled JASS)
Each recipe has a `station` and `evidence` (the JASS function it came from).
"""
import json, os, re, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mpq, w3obj  # noqa: E402

ROOT = os.path.dirname(HERE)


def num(s):
    s = s.strip()
    if s.startswith('$'):
        return int(s[1:], 16)
    if len(s) == 3 and s[0] == s[2] == "'":
        return ord(s[1])
    if s.startswith("'"):
        return s.strip("'")
    if re.fullmatch(r'-?\d+', s):
        return int(s)
    return s


def main(map_path):
    ext = os.path.join(ROOT, 'data', 'map', 'extract')
    if not os.path.exists(os.path.join(ext, 'war3map.j')):
        m = mpq.MPQ(map_path)
        lf = m.read('(listfile)').decode('latin1').replace('\r', '').split('\n')
        for n in set(lf) | set(mpq.COMMON):
            if not n:
                continue
            d = m.read(n)
            if d is None:
                continue
            p = os.path.join(ext, n.replace('\\', '/'))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, 'wb').write(d)
    E = lambda f: os.path.join(ext, f)

    wts = open(E('war3map.wts'), encoding='utf-8-sig', errors='replace').read()
    S = {int(a): b.strip() for a, b in re.findall(r'STRING (\d+)[^{]*\{\r?\n(.*?)\r?\n\}', wts, re.S)}

    def res(v):
        m = re.match(r'TRIGSTR_(\d+)', str(v))
        return S.get(int(m.group(1)), v) if m else v

    def plain(s):
        return re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', str(s)).replace('|n', '\n').strip()

    tskin = w3obj.parse(E('war3mapSkin.w3t'))
    tdata = w3obj.parse(E('war3map.w3t'))
    items = {}
    for k in set(tskin) | set(tdata):
        sm = tskin.get(k, {}).get('mods', {})
        dm = tdata.get(k, {}).get('mods', {})
        tip = plain(res(sm.get('utub', '')))
        slot = re.search(r'(?:Forsaken slot|Slot): (\w+)', tip)
        lines = tip.split('\n')
        gtype = next((lines[n - 1] for n, l in enumerate(lines) if l.startswith('Required level') and n > 0), None)
        items[k] = {
            'base': tdata.get(k, tskin.get(k, {})).get('base'), 'full': tip,
            'name': plain(res(sm.get('unam', k))),
            'class': dm.get('icla'), 'level': dm.get('ilev'), 'life': dm.get('ihtp'),
            'gold': dm.get('igol'), 'slot': slot.group(1) if slot else None,
            'type': re.sub(r'^Artifact ', '', gtype) if gtype and len(gtype) < 30 else None,
            'tip': tip.split('\n')[0][:200],
        }

    useu = w3obj.parse(E('war3map.w3u'))
    uskin = w3obj.parse(E('war3mapSkin.w3u'))
    uname = {k: plain(res(v['mods'].get('unam', k))) for k, v in uskin.items()}

    j = open(E('war3map.j'), encoding='latin1').read()
    F = {m.group(1): m.group(0) for m in re.finditer(r'^function (\S+) takes.*?^endfunction', j, re.M | re.S)}

    def arrays(body):
        out = collections.defaultdict(dict)
        for var, idx, val in re.findall(r"set (\w+)\[(\$?\w+|'.')\]=([^/\n]+)", body):
            out[var][num(idx)] = num(val)
        return out

    def nm(i):
        return items.get(i, {}).get('name', i)

    # Custom items omit level/class when equal to their base item: infer level from the tooltip gear type,
    # class from the Forsaken slot (what Forsaken_GearClass returns).
    SLOT_CLASS = {'Weapon': 'Permanent', 'Chest': 'Purchasable', 'Helm': 'Artifact', 'Offhand': 'PowerUp'}
    TYPE_LEVEL = {'Sword': 2, 'Bow': 3, 'Dagger': 4, 'Spear': 5, 'Axe': 6}  # Loki + CelestialWeapon tables
    votes = collections.defaultdict(collections.Counter)
    for v in items.values():
        if v['type'] and v['level'] is not None:
            votes[(v['slot'], v['type'])][v['level']] += 1
    base_votes = collections.defaultdict(collections.Counter)
    for v in items.values():
        if v['level'] is not None and v['base']:
            base_votes[v['base']][v['level']] += 1
    KW = [(r'\b(dagger|knife)', 4), (r'\b(spear|lance|javelin)', 5), (r'\baxe\b', 6), (r'\bkatana\b', 7), (r'\bbow\b', 3), (r'\bsword\b', 2)]
    for v in items.values():
        v['gclass'] = v['class'] or SLOT_CLASS.get(v['slot'])
        v['glevel'] = v['level']
        if v['glevel'] is None and v['type']:
            c = votes.get((v['slot'], v['type']))
            v['glevel'] = c.most_common(1)[0][0] if c else TYPE_LEVEL.get(v['type'])
        if v['glevel'] is None and v['slot'] == 'Weapon':
            v['glevel'] = next((lv for rx, lv in KW if re.search(rx, (v['name'] + ' ' + v['full']).lower())), None)
            if v['glevel'] is None and base_votes.get(v['base']):
                v['glevel'] = base_votes[v['base']].most_common(1)[0][0]
                v['glevel_guess'] = True

    recipes = []  # {result, ingredients:[{item,qty}], station, how, cost, evidence}

    def add(result, ingr, station, how, evidence, cost=None, qty=None, approx=False):
        r = {'result': result, 'result_name': nm(result), 'ingredients': [
            {'item': i, 'name': nm(i), 'qty': q} for i, q in ingr], 'station': station, 'how': how, 'evidence': evidence}
        if cost:
            r['cost'] = cost
        if qty:
            r['result_qty'] = qty
        if approx:
            r['approx'] = True
        recipes.append(r)

    # 1. Recipe table: "Curse: X" scrolls (single gear item) and "Recipe: X" cooking (shop at a lit fireplace)
    A = arrays(F['Recipe_InitTables'])
    scroll_by_target = {v['name'][7:]: k for k, v in items.items() if v['name'].startswith('Curse: ')}
    recipe_item = {v['name'][8:]: k for k, v in items.items() if v['name'].startswith('Recipe: ')}
    for i, name in A['udg_RecipeName'].items():
        ingr = []
        for n in range(1, 7):
            it = A.get(f'udg_RecipeItem{n}', {}).get(i)
            q = A.get(f'udg_RecipeCharges{n}', {}).get(i) or A.get(f'udg_RecipeCount{n}', {}).get(i) or 1
            if it and it not in ('0000', 0):
                ingr.append((it, q))
        name = name.strip('"')
        if len(ingr) == 1 and name in scroll_by_target:
            add(A['udg_RecipeResult'][i], [(scroll_by_target[name], 1)] + ingr, 'Curse scroll (use on the gear)',
                f'Use "{nm(scroll_by_target[name])}" while holding {nm(ingr[0][0])}', 'Recipe_InitTables + Curse_Make')
        elif name in recipe_item:
            add(A['udg_RecipeResult'][i], ingr, 'Cooking (lit fireplace)',
                f'Buy "{nm(recipe_item[name])}" at a fireplace lit with Firewood with the ingredients (charges) in hero inventory; gives 3 (5 with the cook title)',
                'Recipe_InitTables + Trig_Craft_Recipe_Actions', qty=3)
        else:
            add(A['udg_RecipeResult'][i], ingr, 'Recipe (unknown trigger)', f'RecipeName "{name}"', 'Recipe_InitTables', approx=True)

    # 2. Bazaar (shop n030): sell (pawn) materials to the bazaar, then prepare the recipe, then buy the reward
    bi = arrays(F['Trig_Bazaar_Init_Actions'])
    bd = arrays(F['Bazaar_InitBrowserData'])
    H = collections.defaultdict(dict)
    for v, k, r in re.findall(r'SaveIntegerBJ\(([^,]+), ([^,]+), ([^,]+), udg_BazaarRecipeHash', F['Trig_Bazaar_Recipes_Actions']):
        H[num(r)][num(k)] = num(v)
    for r, h in sorted(H.items()):
        n1, n2 = h.get(1, 0), h.get(2, 0)
        ingr = [(bi['udg_DropItemIdTable'][h[s + 1]], h[s]) for s in range(3, 3 + 2 * n1, 2)]
        for t in range(n2):
            ridx = h.get(4 + 2 * n1 + 2 * t)
            rq = h.get(5 + 2 * n1 + 2 * t)
            add(bi['udg_BazaarResultItem'][ridx], ingr, 'Bazaar',
                'Sell (pawn) the parts to the Bazaar (shared stock), prepare the recipe in the Bazaar browser, then buy the reward',
                'Trig_Bazaar_Recipes_Actions + Bazaar_CraftRecipe',
                cost={'gold': bd['BazaarGoldCost'].get(r), 'crystal_shards': bd['BazaarShardCost'].get(r)},
                qty=rq if rq and rq > 1 else None)

    # 3. Bali Forgefire: base gear + material gem -> result; Celestial Psypher + level-99 weapon -> celestial weapon
    fa = arrays(F['Trig_Forge_Bali_Init_Actions'])
    for i in sorted(fa['udg_ForgeRecipeBase']):
        if True:
            add(fa['udg_ForgeRecipeResult'][i], [(fa['udg_ForgeRecipeBase'][i], 1), (fa['udg_ForgeRecipeMaterial'][i], 1)],
                'Bali Forgefire', 'Give Bali the gear and the material (1 charge used), cast Forge', 'Trig_Forge_Bali_Init_Actions + Trig_Forge_Bali_Craft_Actions')
    for lvl, res_id in fa.get('udg_CelestialWeapon', {}).items():
        bases = sorted(k for k, v in items.items() if v['glevel'] == lvl and v['life'] == 99 and v['gclass'] == 'Permanent' and k != res_id and not k[0].islower())
        add(res_id, [('I0A8', 1)], 'Bali Forgefire (Celestial)',
            f'Give Bali a Celestial Psypher + any unbound weapon with item level {lvl} and tier 99 (consumed), cast Forge',
            'Trig_Forge_Bali_Craft_Actions (CelestialWeapon[GetItemLevel(gear)])', approx=True)
        recipes[-1]['any_of'] = [{'item': b, 'name': nm(b)} for b in bases]

    # 4. Loki reforge: gear of a type + crystal shards -> Shimmering base (then Bali Forgefire)
    lb = F['Trig_Loki_Reforge_Offer_Actions']
    loki = [('Permanent', 2, 'I0L7'), ('Permanent', 5, 'I0L6'), ('Permanent', 6, 'I0L8'), ('Permanent', 7, 'I0L9'),
            ('PowerUp', 1, 'I0LN'), ('PowerUp', 2, 'I0LN'), ('Artifact', 1, 'I0LO'), ('Artifact', 2, 'I0L4'),
            ('Purchasable', 1, 'I0LM'), ('Purchasable', 2, 'I01S'), ('Purchasable', 3, 'I0KQ')]
    for cls, lvl, res_id in loki:
        assert f"'{res_id}'" in lb, res_id
        cand = sorted(k for k, v in items.items() if v['gclass'] == cls and v['glevel'] == lvl and isinstance(v['life'], int)
                      and v['life'] < 45 and k != res_id and not k[0].islower())
        add(res_id, [('crystal_shard', 1)], 'Loki reforge',
            f'Give Loki any {cls.lower()}-class gear with item level {lvl} and tier < 45; costs 1 shard (tier 30-44), 2 (20-29), 3 (<20)',
            'Trig_Loki_Reforge_Offer_Actions', approx=True)
        recipes[-1]['any_of'] = [{'item': b, 'name': nm(b), 'shards': 1 if items[b]['life'] >= 30 else 2 if items[b]['life'] >= 20 else 3} for b in cand]
    items['crystal_shard'] = {'name': 'Crystal Shard (currency)'}

    # 5. Book of Elements + gem -> element book
    bb = F['Trig_Book_TransformGem_Actions']
    for gem, book in re.findall(r"GetSpellTargetItem\(\)\) == '(\w{4})'.*?\n\s*set udg_TempItemId='(\w{4})'", bb):
        add(book, [('I0BN', 1), (gem, 1)], 'Book of Elements (use on a gem)', 'Use Book of Elements on the gem', 'Trig_Book_TransformGem_Actions')

    # 6. Materia that levels up when its charges run out
    for n, b in F.items():
        m = re.match(r'Trig_Item_Upgrade_(\w+)_Actions$', n)
        if m:
            src = re.search(r"GetItemTypeId\(GetManipulatedItem\(\)\) == '(\w{4})'", F.get(f'Trig_Item_Upgrade_{m.group(1)}_Conditions', ''))
            dst = re.search(r"UnitAddItemByIdSwapped\('(\w{4})'", b)
            if src and dst:
                add(dst.group(1), [(src.group(1), 1)], 'Materia growth', 'Use the materia until its charges reach 0', n)

    # 7. Materia altar (4 master materia on 4 altars) and Celestium trade
    ma = F['Trig_Materia_Altar_Ritual_Actions']
    masters = re.findall(r"udg_MateriaAltarDone\[\d\] == false.*?\n\s*if \( \(GetItemTypeId\(GetManipulatedItem\(\)\) == '(\w{4})'", ma)
    out = re.findall(r"CreateItemLoc\('(\w{4})'", ma)
    if masters and out:
        add(out[-1], [(x, 1) for x in masters], 'Materia altars', 'Drop each master materia on its altar', 'Trig_Materia_Altar_Ritual_Actions')
    ct = F['Trig_Celestium_Trade_Actions']
    cel = re.search(r"== '(\w{4})'", ct)
    if cel:
        add('I0A8', [(cel.group(1), 3)], 'Celestium trade', 'Hold 3 stacked Celestium and use the trade item', 'Trig_Celestium_Trade_Actions')

    # where ingredients come from: shops (unit sell lists) and script functions that create the item
    shops = collections.defaultdict(set)
    for uid, o in useu.items():
        for f in ('usei', 'useu'):
            for it in str(o['mods'].get(f) or '').split(','):
                if it:
                    shops[it].add(uname.get(uid, uid))
    creators = collections.defaultdict(set)
    for n, b in F.items():
        for it in re.findall(r"(?:CreateItem(?:Loc)?|UnitAddItemById(?:Swapped)?|AddItemToStock(?:BJ)?)\('(\w{4})'", b):
            creators[it].add(n)

    def pretty(fn):
        fn = re.sub(r'^(Trig_|Loot_)', '', fn)
        return re.sub(r'_(Actions|Func\d+\w*)$', '', fn).replace('_', ' ')

    def sources(i):
        s = {}
        if shops.get(i):
            s['shops'] = sorted(shops[i])
        if creators.get(i):
            s['script'] = sorted({pretty(f) for f in creators[i]})[:12]
        return s

    made = collections.defaultdict(list)
    used = collections.defaultdict(list)
    for r in recipes:
        made[r['result']].append(r)
        for g in r['ingredients'] + r.get('any_of', []):
            used[g['item']].append({'result': r['result'], 'result_name': r['result_name'], 'station': r['station'],
                                    'qty': g.get('qty', 1), **({'alternative': True} if g in r.get('any_of', []) else {})})
    every = sorted(set(made) | set(used))
    crafting = {
        'map': os.path.basename(map_path),
        'stations': sorted({r['station'] for r in recipes}),
        'recipes': recipes,
        'items': {i: {'name': nm(i), **({'slot': items[i]['slot']} if items.get(i, {}).get('slot') else {}),
                      'made_from': [k for k, r in enumerate(recipes) if r['result'] == i],
                      'used_in': [k for k, r in enumerate(recipes) if any(g['item'] == i for g in r['ingredients'] + r.get('any_of', []))],
                      'sources': sources(i)} for i in every},
    }
    reverse = {i: {'name': nm(i), 'used_in': used[i]} for i in sorted(used)}
    os.makedirs(os.path.join(ROOT, 'data'), exist_ok=True)
    json.dump(crafting, open(os.path.join(ROOT, 'data', 'crafting.json'), 'w'), indent=1, ensure_ascii=False)
    json.dump(reverse, open(os.path.join(ROOT, 'data', 'crafting-reverse.json'), 'w'), indent=1, ensure_ascii=False)
    c = collections.Counter(r['station'] for r in recipes)
    print('recipes', len(recipes), dict(c), 'items', len(every))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'data', 'map', 'FFERPG-0.9.8.0.w3x'))
