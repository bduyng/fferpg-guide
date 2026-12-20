"""Build data/quests.json from an FFERPG map (decompiled war3map.j + object data).

Usage: python3 -I scripts/build_quests.py   (needs data/map/extract; run build_crafting.py first if missing)

Every quest is a `Quest_Define(...)` call of the map's quest engine (TQuestEngine library). For each one:
  steps        Quest_AddStep / Quest_Deliver / Quest_Hunt ... in order, with NPC/target unit, log text, rewards
  giver/area   first step's NPC; area = nearest travel waypoint to the NPC's placed position (inferred)
  module       comment header of the //library the define lives in (written by the map's maintainer)
  unlocked_by  backward walk of the call/trigger graph from every Quest_MakeAvailable/Quest_Start of the
               quest until a function that belongs to another quest (step hook, Quest_StepDone, quest module)
  unlocks      the reverse of unlocked_by
  bosses       Kill-step targets + units the module puts in udg_BossUnits; stats/abilities from war3map.w3u,
               elemental profile from the Weakness/Resistance/Immunity/Absorption abilities the damage engine reads
  counters     inferred: jobs whose skills deal an element the boss is weak to (skill element from tooltip
               text), and physical-vs-magic hints from Non-Elemental Resistance/Immunity. Marked "inferred".
"""
import json, os, re, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w3obj  # noqa: E402

ROOT = os.path.dirname(HERE)
EXT = os.path.join(ROOT, 'data', 'map', 'extract')
E = lambda f: os.path.join(EXT, f)

ELEMENTS = ['Fire', 'Ice', 'Thunder', 'Water', 'Earth', 'Wind']


def plain(s):
    return re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', str(s)).replace('|n', '\n').strip()


def main():
    src = open(E('war3map.j'), encoding='utf-8', errors='replace').read()
    lines = src.split('\n')
    wts = open(E('war3map.wts'), encoding='utf-8-sig', errors='replace').read()
    S = {int(a): b.strip() for a, b in re.findall(r'STRING (\d+)[^{]*\{\r?\n(.*?)\r?\n\}', wts, re.S)}
    res = lambda v: S.get(int(m.group(1)), v) if (m := re.match(r'TRIGSTR_(\d+)', str(v))) else v

    # ---- names from the decompiler's comments: 'XXXX': unit "Name" ----
    names = {'unit': {}, 'ability': {}, 'item': {}}
    for raw, kind, nm in re.findall(r"'(\w{4})': (unit|ability|item) \"([^\"]*)\"", src):
        names[kind].setdefault(raw, nm)
    uskin = w3obj.parse(E('war3mapSkin.w3u'))
    udata = w3obj.parse(E('war3map.w3u'))
    askin = w3obj.parse(E('war3mapSkin.w3a'), levels=True)
    for k, o in uskin.items():
        if 'unam' in o['mods']:
            names['unit'][k] = plain(res(o['mods']['unam']))
    for k, o in askin.items():
        if 'anam' in o['mods']:
            names['ability'][k] = plain(res(o['mods']['anam']))
    proper = {}
    for k, o in uskin.items():
        if o['mods'].get('upro'):
            proper[k] = plain(res(o['mods']['upro'])).split(',')[0].strip()
    uname = lambda t: names['unit'].get(t, t)
    pname = lambda t: proper.get(t) or None
    aname = lambda a: names['ability'].get(a, a)

    # ---- functions, libraries ----
    funcs = {}  # name -> (start, end) line idx
    lib_of_line = [None] * len(lines)
    libs = {}  # lib -> {'start','end','header'}
    cur_lib, fn, fstart = None, None, 0
    for i, l in enumerate(lines):
        m = re.match(r'//library (\w+):\s*$', l)
        if m:
            cur_lib = m.group(1)
            hdr = []
            j = i + 1
            while j < len(lines) and lines[j].startswith('//') and not lines[j].startswith('//library'):
                hdr.append(lines[j][2:].strip())
                j += 1
            libs[cur_lib] = {'start': i, 'header': ' '.join(h for h in hdr if h)}
        elif re.match(r'//library \w+ ends', l):
            if cur_lib:
                libs[cur_lib]['end'] = i
            cur_lib = None
        lib_of_line[i] = cur_lib
        m = re.match(r'function (\w+) takes', l)
        if m:
            fn, fstart = m.group(1), i
        elif l.startswith('endfunction') and fn:
            funcs[fn] = (fstart, i)
            fn = None
    body = lambda f: '\n'.join(lines[funcs[f][0]:funcs[f][1] + 1])
    lib_of = lambda f: lib_of_line[funcs[f][0]]

    # ---- placed units, rects, travel waypoints ----
    place = {}
    for g, t, x, y in re.findall(r"set (gg_unit_\w+)=BlzCreateUnitWithSkin\(\w+, '(\w{4})', (-? ?[\d.]+), (-? ?[\d.]+),", src):
        place[g] = (t, float(x.replace(' ', '')), float(y.replace(' ', '')))
    rects = {}
    for g, a, b, c, d in re.findall(r'set (gg_rct_\w+)=Rect\((-? ?[\d.]+), (-? ?[\d.]+), (-? ?[\d.]+), (-? ?[\d.]+)\)', src):
        a, b, c, d = (float(v.replace(' ', '')) for v in (a, b, c, d))
        rects[g] = ((a + c) / 2, (b + d) / 2)
    waypoints = []
    for nm, r in re.findall(r'call Travel_AddDestination\("([^"]*)" , (gg_rct_\w+)', src):
        if r in rects:
            waypoints.append((plain(nm), rects[r]))

    def area_of(x, y):
        if not waypoints:
            return None
        nm, (wx, wy) = min(waypoints, key=lambda w: (w[1][0] - x) ** 2 + (w[1][1] - y) ** 2)
        return {'near_waypoint': nm, 'distance': round(((wx - x) ** 2 + (wy - y) ** 2) ** .5), 'x': round(x), 'y': round(y)}

    def unit_ref(g):
        if not g or g == 'null':
            return None
        m = re.match(r'gg_unit_(\w{4})_(\d+)', g)
        if not m:
            return {'ref': g}
        t = m.group(1)
        out = {'ref': g, 'type': t, 'name': uname(t)}
        if pname(t) and pname(t) != out['name']:
            out['proper'] = pname(t)
        if g in place:
            out['area'] = area_of(place[g][1], place[g][2])
        return out

    # ---- call / trigger graph ----
    trig_actions = collections.defaultdict(set)   # trigger -> action/condition functions
    trig_events = collections.defaultdict(list)
    callers = collections.defaultdict(set)        # function -> functions that call/reference it
    trig_firers = collections.defaultdict(set)    # trigger -> functions that enable/execute it
    for f in funcs:
        b = body(f)
        for t, g in re.findall(r'TriggerAdd(?:Action|Condition)\((gg_trg_\w+), (?:Condition\()?function (\w+)', b):
            trig_actions[t].add(g)
        for t in re.findall(r'call TriggerRegister\w+\((gg_trg_\w+)', b):
            ev = re.search(r'call (TriggerRegister\w+)\(' + t + r'([^\n]*)', b)
            trig_events[t].append((ev.group(1) + ev.group(2))[:120])
        refs = set(re.findall(r'(?:call |function )(\w+)', b)) | set(re.findall(r'ExecuteFunc\("(\w+)"', b)) | set(re.findall(r'Quest_On\w+\(q , "(\w+)"', b))
        for g in refs:
            if g in funcs and g != f:
                callers[g].add(f)
        for t in set(re.findall(r'(?:EnableTrigger|TriggerExecute|ConditionalTriggerExecute|TriggerExecuteBJ)\((gg_trg_\w+)', b)):
            if not f.startswith('Register_'):
                trig_firers[t].add(f)
    action_of = collections.defaultdict(set)  # function -> triggers it is an action of
    for t, fs in trig_actions.items():
        for g in fs:
            action_of[g].add(t)

    # ---- quests ----
    quests = []
    var_to_q = {}
    for f in funcs:
        b = body(f)
        for m in re.finditer(r'=Quest_Define\("([^"]*)" , (QUEST_\w+) , (\d+) , "([^"]*)"\)', b):
            q = {'name': m.group(1), 'kind': 'main' if m.group(2) == 'QUEST_MAIN' else 'side',
                 'log_index': int(m.group(3)), 'icon': m.group(4).split('\\')[-1].replace('.blp', ''),
                 'define_function': f, 'module': lib_of(f)}
            vm = re.search(r'set (QUEST_\w+)=q', b)
            q['var'] = vm.group(1) if vm else None
            steps = []
            hooks = []
            pending = ''
            for l in b.split('\n'):
                l = l.strip()
                cm = re.match(r'// ?(\d+\..*)', l)
                if cm:
                    pending = cm.group(1)
                    continue
                if l.startswith('//') and pending:
                    pending += ' ' + l[2:].strip()
                    continue
                if re.match(r'call Quest_(AddStep|Talk|Return|Kill|Deliver|Hunt|Reach|Custom)\(', l):
                    label, pending = pending, ''
                mm = re.match(r'call Quest_AddStep\(\(?q \)? , QUEST_STEP_(\w+) , \(? ?(\w+) ?\)? , \(? ?"(.*)"\)?\)', l)
                if mm:
                    steps.append({'note': label, 'type': mm.group(1).lower(), 'unit': unit_ref(mm.group(2)), 'log': plain(mm.group(3)), 'lines': 0})
                    continue
                mm = re.match(r'call Quest_(Talk|Return|Kill)\(q , (\w+) , "(.*)"\)', l)
                if mm:
                    steps.append({'note': label, 'type': mm.group(1).lower(), 'unit': unit_ref(mm.group(2)), 'log': plain(mm.group(3)), 'lines': 0})
                    continue
                mm = re.match(r'call Quest_Deliver\(q , (\w+) , \'(\w{4})\' , (\d+) , "(.*?)" , "(.*)"\)', l)
                if mm:
                    steps.append({'note': label, 'type': 'deliver', 'unit': unit_ref(mm.group(1)), 'item': {'id': mm.group(2), 'name': names['item'].get(mm.group(2), mm.group(2))},
                                  'needed': int(mm.group(3)), 'log': plain(mm.group(5)), 'lines': 0})
                    continue
                mm = re.match(r'call Quest_Hunt\(q , (\w+) , (\w+) , "(.*?)" , "(.*)"\)', l)
                if mm:
                    n = mm.group(2)
                    n = int(n[1:], 16) if n.startswith('$') else int(n) if n.isdigit() else n
                    steps.append({'note': label, 'type': 'hunt', 'needed': n, 'label': plain(mm.group(3)), 'targets': [], 'log': plain(mm.group(4)), 'lines': 0})
                    continue
                mm = re.match(r"call Quest_HuntTarget\(q , '(\w{4})'\)", l)
                if mm and steps:
                    steps[-1].setdefault('targets', []).append({'type': mm.group(1), 'name': uname(mm.group(1))})
                    continue
                mm = re.match(r'call Quest_Reach\(q , (\w+) , "(.*)"\)', l)
                if mm:
                    steps.append({'note': label, 'type': 'reach', 'rect': mm.group(1), 'log': plain(mm.group(2)), 'lines': 0})
                    continue
                mm = re.match(r'call Quest_Custom\(q , "(.*)"\)', l)
                if mm:
                    steps.append({'note': label, 'type': 'custom', 'log': plain(mm.group(1)), 'lines': 0})
                    continue
                if not steps:
                    continue
                if re.match(r'call Quest_Say', l):
                    steps[-1]['lines'] += 1
                    if steps[-1]['lines'] <= 2:
                        sm = re.search(r'"(.*)"\)', l)
                        if sm:
                            steps[-1].setdefault('dialogue', []).append(plain(sm.group(1))[:300])
                mm = re.match(r'call Quest_Reward\(q , (\d+) , (\d+)\)', l)
                if mm:
                    steps[-1]['reward'] = {'gold': int(mm.group(1)), 'xp': int(mm.group(2))}
                mm = re.match(r'call Quest_OnDone\(q , "(\w+)"\)', l)
                if mm:
                    steps[-1]['hook'] = mm.group(1)
                    hooks.append(mm.group(1))
                mm = re.match(r'call Quest_OnPickup\(q , "(.*?)" , "(\w*)"\)', l)
                if mm and mm.group(2):
                    hooks.append(mm.group(2))
            for s in steps:
                if not s.get('unit'):
                    s.pop('unit', None)
                # custom steps: the trigger named in the step comment tells which NPC it waits for
                if 'unit' not in s:
                    for t in re.findall(r'gg_trg_\w+', s['note']):
                        s.setdefault('triggers', []).append(t)
            q['steps'] = steps
            q['hooks'] = hooks
            quests.append(q)
            if q['var']:
                var_to_q.setdefault(q['var'], []).append(q)

    talk_npcs = set(re.findall(r'Unit_PlayersNearby\(udg_TalkRange , (gg_unit_\w+)', src))
    for q in quests:
        for st in q['steps']:
            if 'unit' in st:
                continue
            for t in st.get('triggers', []):
                for g in trig_actions.get(t, ()):
                    mm = re.search(r'Unit_PlayersNearby\(udg_TalkRange , (gg_unit_\w+)', body(g))
                    if mm:
                        st['unit'] = unit_ref(mm.group(1))
                        st['unit_from'] = t
                        break
                if 'unit' in st:
                    break

    # functions that "belong" to a quest step: step hooks and Quest_StepDone callers
    owner = collections.defaultdict(dict)  # function -> {quest var: step label}
    for q in quests:
        for n, st in enumerate(q['steps'], 1):
            if st.get('hook') in funcs:
                owner[st['hook']][q['var']] = 'after step %d' % n
        for h in q['hooks']:
            if h in funcs:
                owner[h].setdefault(q['var'], 'during the quest')
    for f in funcs:
        for v in set(re.findall(r'Quest_StepDone\((QUEST_\w+)', body(f))):
            owner[f].setdefault(v, 'completes a step')
    starts = collections.defaultdict(set)  # function -> quest vars it starts / makes available
    for f in funcs:
        for v in re.findall(r'Quest_(?:MakeAvailable|Start|StartSilent)\((QUEST_\w+)', body(f)):
            starts[f].add(v)
    mod_owner = collections.defaultdict(set)
    for q in quests:
        if q['module']:
            mod_owner[q['module']].add(q['var'])
    SPECIAL_LIBS = {'TEpilogue': 'epilogue', 'TEnding': 'ending'}

    def explain(f):
        i = funcs[f][0] - 1
        c = []
        while i >= 0 and lines[i].startswith('//') and not lines[i].startswith('//library'):
            c.insert(0, lines[i][2:].strip())
            i -= 1
        return ' '.join(c)[:300]

    def start_fns(v):
        # the quest's own start wrappers (Define-and-start helpers) count as start sites too
        out = {f for f, vs in starts.items() if v in vs}
        for f in list(out):
            if len(body(f)) < 400 and lib_of(f) == next((q['module'] for q in quests if q['var'] == v), None):
                out |= {g for g in callers.get(f, ()) if g not in starts or starts[g] <= {v}}
        return out

    for q in quests:
        v = q['var']
        sites = sorted(start_fns(v)) if v else []
        q['start_sites'] = sites
        edges, events, seen = [], [], set()
        frontier = [(f, 0, [f]) for f in sites]
        while frontier:
            f, d, path = frontier.pop(0)
            if f in seen or d > 8:
                continue
            seen.add(f)
            lib = lib_of(f)
            if lib and lib.startswith('TStorySkip'):
                edges.append({'how': 'story-skip', 'via': path[::-1]})
                continue
            if lib in SPECIAL_LIBS:
                edges.append({'how': SPECIAL_LIBS[lib], 'via': path[::-1]})
                continue
            if f == 'Trig_QuestCount_Milestones_Actions' and d > 0:
                prev = path[-2]
                trg = [t for t in action_of.get(prev, ())]
                n = None
                for blk in re.findall(r'udg_StoryProgress == (\d+)\) \).*?endif', body(f), re.S):
                    pass
                for mm in re.finditer(r'if \( \(udg_StoryProgress == (\d+)\) \).*?endif', body(f), re.S):
                    if any(t in mm.group(0) for t in trg):
                        n = int(mm.group(1))
                edges.append({'how': 'story-count', 'when': 'after %s story quests are done' % n, 'count': n, 'via': path[::-1]})
                continue
            o = {k: w for k, w in owner.get(f, {}).items() if k != v}
            if o:
                for ov, w in o.items():
                    edges.append({'quest_var': ov, 'how': 'step', 'when': w, 'via': path[::-1]})
                continue
            co = starts.get(f, set()) - {v}
            if d > 0:
                for g in callers.get(path[-2], ()) if False else ():
                    pass
            if co and d > 0:
                for ov in co:
                    edges.append({'quest_var': ov, 'how': 'with', 'when': 'offered together when this quest starts', 'via': path[::-1]})
                continue
            mo = mod_owner.get(lib, set()) - {v}
            if len(mo) == 1 and d > 0:
                ov = next(iter(mo))
                edges.append({'quest_var': ov, 'how': 'module', 'when': 'code of that quest', 'via': path[::-1]})
                continue
            nxt = set(callers.get(f, ()))
            for t in action_of.get(f, ()):
                for ev in trig_events.get(t, []):
                    events.append({'trigger': t, 'event': ev, 'function': f})
                nxt |= trig_firers.get(t, set())
            for g in nxt:
                if not g.startswith(('Quest_', 'QuestEngine_', 'Register_', 'RegisterTriggers_')):
                    frontier.append((g, d + 1, path + [g]))
        # per start site keep only the nearest quest edges (farther ones are earlier links of the same chain)
        best = {}
        for e in edges:
            if e.get('quest_var'):
                best[e['via'][-1]] = min(best.get(e['via'][-1], 99), len(e['via']))
        edges = [e for e in edges if not e.get('quest_var') or len(e['via']) == best[e['via'][-1]]]
        dedup = {}
        for e in edges:
            k = (e.get('quest_var'), e['how'], e.get('count'))
            if k not in dedup or len(e['via']) < len(dedup[k]['via']):
                dedup[k] = e
        for e in dedup.values():
            e['note'] = explain(e['via'][0]) if e['via'][0] in funcs else ''
        q['unlocked_by'] = list(dedup.values())
        q['start_events'] = events[:8]
        q['start_notes'] = [explain(f) for f in sites if explain(f)][:4]
        req = set()
        for f in [x for x in seen if x in sites or any(x in callers.get(y, ()) or x in {z for t in action_of.get(y, ()) for z in trig_firers.get(t, ())} for y in sites)]:
            b = body(f)
            req |= set(re.findall(r'IsQuestCompleted\(udg_((?:Side|Main)Quest\[\w+\])\)', b))
            req |= set(re.findall(r'QuestState\[(QUEST_\w+)\] == QUEST_STATE_DONE', b))
        q['checks'] = sorted(req)

    # ---- bosses and module facts ----
    elem_abils = {}
    for a, nm in names['ability'].items():
        m = re.match(r'(Fire|Ice|Thunder|Water|Earth|Wind|Omni|Non-Elemental) (Weakness|Resistance|Immunity|Absorption|Absorb|Ward|Wall)$', nm)
        if m:
            tier = {'Weakness': 'weak', 'Resistance': 'resist', 'Ward': 'resist', 'Immunity': 'immune', 'Wall': 'immune', 'Absorption': 'absorb', 'Absorb': 'absorb'}[m.group(2)]
            elem_abils[a] = (m.group(1), tier)
        elif nm in ('Shifting Elements', 'Random Omni Absorb'):
            elem_abils[a] = (nm, 'special')

    def unit_profile(t, extra_abils=()):
        mods = udata.get(t, {}).get('mods', {})
        abils = [a for a in str(mods.get('uabi', '')).split(',') if a] + [a for a in extra_abils]
        hab = [a for a in str(mods.get('uhab', '')).split(',') if a]
        prof = collections.defaultdict(list)
        for a in abils + hab:
            if a in elem_abils:
                e, tier = elem_abils[a]
                prof[tier].append(e)
        p = {'type': t, 'name': uname(t), 'base': udata.get(t, {}).get('base', t)}
        if pname(t) and pname(t) != p['name']:
            p['proper'] = pname(t)
        if p['name'] == t:
            p['stock'] = True  # stock WC3 unit, name not in map data
        for k, f, cast in (('hp', 'uhpm', int), ('armor', 'udef', float), ('level', 'ulev', int), ('attack_type', 'ua1t', str),
                           ('armor_type', 'udty', str), ('damage_base', 'ua1b', int), ('str', 'ustr', int), ('agi', 'uagi', int), ('int', 'uint', int)):
            if f in mods and mods[f] not in ('', None):
                try:
                    p[k] = cast(mods[f])
                except ValueError:
                    p[k] = mods[f]
        skip = {'AInv', 'Avul', 'Aloc', 'Amov'}
        p['abilities'] = [aname(a) for a in dict.fromkeys(abils + hab) if a not in skip and a not in elem_abils]
        p['elements'] = {k: sorted(set(v)) for k, v in prof.items()}
        return p

    boss_extra = collections.defaultdict(set)
    for f in funcs:
        for a, g in re.findall(r"UnitAddAbility(?:BJ)?\('(\w{4})', (gg_unit_\w+)\)", body(f)):
            if a in elem_abils:
                boss_extra[g].add(a)

    # boss modules: libraries that put units into udg_BossUnits, linked to the quest modules that fire their triggers
    lib_boss = collections.defaultdict(dict)
    cur, last, vt = None, None, {}
    for l in lines:
        mm = re.match(r'//library (\w+):', l)
        if mm:
            cur, vt = mm.group(1), {}
        mm = re.search(r"(?:CreateNUnitsAtLoc\(\d+, |CreateUnit(?:AtLoc|Loc)?\([^,]+, |BlzCreateUnitWithSkin\([^,]+, )'(\w{4})'", l)
        if mm:
            last = mm.group(1)
        mm = re.match(r'\s*set (udg_\w+(?:\[[^\]]*\])?)=(?:GetLastCreatedUnit\(\)|bj_lastCreatedUnit)', l)
        if mm and last:
            vt[mm.group(1)] = last
        for g in re.findall(r'GroupAddUnit(?:Simple)?\(([\w\[\]]+), udg_BossUnits\)', l):
            if g.startswith('gg_unit_'):
                lib_boss[cur][g] = 'boss module ' + str(cur)
            elif g in vt:
                lib_boss[cur]['type:' + vt[g]] = 'boss module %s (%s)' % (cur, g)
    lib_trigs = collections.defaultdict(set)
    for f in funcs:
        for t in re.findall(r'set (gg_trg_\w+)=CreateTrigger', body(f)):
            lib_trigs[lib_of(f)].add(t)
    NOT_LINK = {'TForsakenFreshLoad', 'TMapBootstrap', 'TEpilogue', 'TCrystalBall', 'TDarkEidolons'}
    fires_lib = collections.defaultdict(set)  # lib -> libs whose triggers it fires
    for f in funcs:
        lf = lib_of(f)
        if lf in NOT_LINK or not lf or f.startswith('Register'):
            continue
        b = body(f)
        for t in re.findall(r'(?:EnableTrigger|TriggerExecute|ConditionalTriggerExecute)\((gg_trg_\w+)', b):
            for bl in lib_boss:
                if bl != lf and t in lib_trigs[bl]:
                    fires_lib[lf].add(bl)
        for c in re.findall(r'ExecuteFunc\("(\w+)"', b):
            if c in funcs and lib_of(c) in lib_boss and lib_of(c) != lf:
                fires_lib[lf].add(lib_of(c))

    def boss_libs_for(lib):
        out, todo = set(), [lib]
        while todo:
            x = todo.pop()
            for y in fires_lib.get(x, ()):
                if y not in out and not (y.startswith('TStorySkip')):
                    out.add(y)
                    todo.append(y)
        return out

    for q in quests:
        lib = q['module']
        own = [q['define_function']] + [h for h in q['hooks'] if h in funcs] + q.get('start_sites', [])
        for st in q['steps']:
            for t in st.get('triggers', []):
                for g in trig_actions.get(t, ()):
                    own.append(g)
                    own += [c for c in re.findall(r'(?:call |ExecuteFunc\(")(\w+)', body(g)) if c in funcs and lib_of(c) == lib_of(g)]
        shared = len(mod_owner.get(lib, ())) > 1
        lib_funcs = sorted(set(own)) if shared or not lib else sorted(set(own) | {f for f in funcs if lib_of(f) == lib})
        q['module_header'] = libs.get(lib, {}).get('header', '')[:900] if lib else ''
        bosses = {}
        for s in q['steps']:
            if s['type'] == 'kill' and s.get('unit', {}).get('type'):
                bosses[s['unit']['ref']] = 'kill step'
            if s['type'] == 'hunt':
                for t in s.get('targets', []):
                    bosses.setdefault('type:' + t['type'], 'hunt target')
        items, gold = [], []
        var_type = {}
        for f in lib_funcs:
            last = None
            for l in body(f).split('\n'):
                mm = re.search(r"(?:CreateNUnitsAtLoc\(\d+, |CreateUnit(?:AtLoc|Loc)?\([^,]+, |BlzCreateUnitWithSkin\([^,]+, )'(\w{4})'", l)
                if mm:
                    last = mm.group(1)
                mm = re.match(r'\s*set (udg_\w+(?:\[[^\]]*\])?)=(?:GetLastCreatedUnit\(\)|bj_lastCreatedUnit)', l)
                if mm and last:
                    var_type[mm.group(1)] = last
        for f in lib_funcs:
            b = body(f)
            for g in re.findall(r'GroupAddUnit(?:Simple)?\((udg_\w+(?:\[[^\]]*\])?), udg_BossUnits\)', b):
                if g in var_type:
                    bosses.setdefault('type:' + var_type[g], 'boss (udg_BossUnits, %s)' % g)
            for g in re.findall(r'GroupAddUnit(?:Simple)?\((gg_unit_\w+), udg_BossUnits\)', b):
                bosses.setdefault(g, 'boss (udg_BossUnits)')
            if any('DEATH' in ev for t in action_of.get(f, ()) for ev in trig_events.get(t, [])):
                for g in re.findall(r'(?:GetDyingUnit|GetTriggerUnit)\(\) == (gg_unit_\w+)', b):
                    bosses.setdefault(g, 'its death advances the quest')
            for it in re.findall(r"(?:CreateItem(?:Loc)?|UnitAddItemById(?:Swapped)?|UnitAddItemToSlotById|Inv_Give\w*)\('(\w{4})'", b):
                items.append({'id': it, 'name': names['item'].get(it, it), 'function': f})
            for amt in re.findall(r'AdjustPlayerStateBJ\((\d+), [^,]+, PLAYER_STATE_RESOURCE_GOLD\)', b):
                gold.append({'gold': int(amt), 'function': f})
        for bl in sorted(boss_libs_for(lib)) if lib else []:
            if bl in mod_owner and bl != lib:
                continue  # another quest's own module
            for ref, why in lib_boss[bl].items():
                bosses.setdefault(ref, why)
        q['items_in_module'] = [dict(t) for t in {(i['id'], i['name'], i['function']) for i in items} for t in [{'id': t[0], 'name': t[1], 'function': t[2]}]] if False else \
            list({(i['id'], i['function']): i for i in items}.values())
        q['gold_in_module'] = gold
        q['bosses'] = []
        npc_refs = {st['unit']['ref'] for st in q['steps'] if st.get('unit') and st['type'] not in ('kill',)}
        for ref, why in bosses.items():
            if ref in npc_refs or ref in talk_npcs:
                continue
            if ref.startswith('type:'):
                t, g = ref[5:], None
            else:
                t, g = ref.split('_')[2], ref
            p = unit_profile(t, boss_extra.get(g, ()))
            p['ref'] = g
            p['why'] = why
            if g in place:
                p['area'] = area_of(place[g][1], place[g][2])
            q['bosses'].append(p)

    # ---- job skills and their elements (from tooltips: "<element> damage") ----
    m = re.search(r'function Trig_Init_JobTables_Actions.*?endfunction', src, re.S)
    jt = m.group(0)
    ix = lambda t: int(t[1:], 16) if t.startswith('$') else int(t)
    jobs = {}
    for idx, nm in re.findall(r'set udg_JobName\[(\$?\w+)\]="([^"]*)"', jt):
        jobs[ix(idx)] = {'name': nm, 'skills': [], 'abil_ids': []}
    for idx, t in re.findall(r"set udg_JobUnitType\[(\$?\w+)\]='(\w{4})'", jt):
        jobs[ix(idx)]['unit'] = t
        jobs[ix(idx)]['abil_ids'] += [a for a in str(udata.get(t, {}).get('mods', {}).get('uhab', '')).split(',') if a]
    for idx, a in re.findall(r"set udg_JobSkill\[(\$?\w+)\]='(\w{4})'", jt):
        j = (ix(idx) - 1) // 5
        if j in jobs and a not in jobs[j]['abil_ids']:
            jobs[j]['abil_ids'].append(a)
    # elements set in a skill's own JASS library (udg_DamageElement=n inside library T<SkillName>)
    EN = {1: 'Fire', 2: 'Ice', 3: 'Thunder', 4: 'Water', 5: 'Earth', 6: 'Wind'}
    lib_el = collections.defaultdict(set)
    cur = None
    for l in lines:
        mm = re.match(r'//library (\w+):', l)
        if mm:
            cur = re.sub(r'^T(?:Spell)?', '', mm.group(1)).lower()
        mm = re.search(r'set udg_DamageElement=([1-6])\b', l)
        if mm and cur:
            lib_el[cur].add(EN[int(mm.group(1))])
    key = lambda n: re.sub(r'[^a-z]', '', n.lower())
    EL_RE = re.compile(r'\b(fire|ice|thunder|lightning|water|earth|wind|holy|dark)(?:-elemental)?\s+(?:magic\s+|physical\s+)?damage', re.I)
    HDR_RE = re.compile(r'\b(Fire|Ice|Thunder|Lightning|Water|Earth|Wind|Holy|Dark)(?:-elemental)? (?:Spell|Magic|Skill|Technique|Summon)\b')
    for j in jobs.values():
        for a in j.pop('abil_ids'):
            mods = askin.get(a, {}).get('mods', {})
            tip = ' '.join(plain(res(v)) for k, v in mods.items() if k.startswith(('aub1', 'atp1')))
            nm = aname(a).lstrip('!')
            if not nm or nm == a:
                continue
            el = {{'lightning': 'Thunder'}.get(x.lower(), x.capitalize()) for x in EL_RE.findall(tip) + HDR_RE.findall(tip)}
            k = key(nm)
            code_el = set().union(*[v for lk, v in lib_el.items() if lk == k or (len(lk) >= 6 and k.endswith(lk))]) if k else set()
            el = sorted(el | code_el)
            j['skills'].append({'id': a, 'name': nm, 'elements': el,
                                'non_elemental': bool(re.search(r'non-elemental\s+(?:\w+\s+)?(?:damage|spell)|true\s+damage', tip, re.I))})
        j['elements'] = sorted({e for s in j['skills'] for e in s['elements']})

    def counters(p):
        out = []
        el = p['elements']
        for e in el.get('weak', []):
            es = ELEMENTS if e == 'Omni' else [e]
            js = sorted({jb['name'] for jb in jobs.values() for s in jb['skills'] if set(es) & set(s['elements'])})
            out.append({'element': e, 'kind': 'weak', 'jobs': js, 'inferred': True,
                        'note': 'map: takes extra damage from %s; jobs = skills whose tooltip names the element' % e})
        bad = sorted(set(el.get('resist', []) + el.get('immune', []) + el.get('absorb', [])) - {'Non-Elemental'})
        if bad:
            out.append({'kind': 'avoid', 'elements': bad, 'inferred': False, 'note': 'map: resists/ignores/absorbs these elements'})
        if 'Non-Elemental' in el.get('resist', []) + el.get('immune', []):
            js = sorted({jb['name'] for jb in jobs.values() if jb['elements']})
            out.append({'kind': 'non_elemental_resist', 'jobs': js, 'inferred': True,
                        'note': 'map: plain (non-elemental) damage cut 87.5% or to 0; use elemental skills/enchant (Enfire etc.)'})
        if 'Magicdamage Reduction' in p.get('abilities', []):
            out.append({'kind': 'magic_reduction', 'inferred': True,
                        'note': 'has "Magicdamage Reduction" (name only; amount not read): physical damage likely better'})
        if 'special' in el:
            out.append({'kind': 'special', 'elements': el['special'], 'inferred': False,
                        'note': 'Shifting Elements: weak to Omni and the opposite of its current element, else immune-tier'})
        return out

    for q in quests:
        for p in q['bosses']:
            p['counters'] = counters(p)

    # ---- unlocks (reverse) and final shape ----
    by_var = {}
    for q in quests:
        q['id'] = re.sub(r'[^a-z0-9]+', '-', q['name'].lower()).strip('-')
    # merge duplicate defines (same var) as variants
    merged = {}
    for q in quests:
        k = (q['kind'], q['log_index'], q['name'])
        if k in merged:
            merged[k].setdefault('variants', []).append({'define_function': q['define_function'], 'steps': q['steps']})
            merged[k].setdefault('variant_vars', []).append(q['var'])
            have = {(y.get('quest_var'), y['how']) for y in merged[k]['unlocked_by']}
            merged[k]['unlocked_by'] += [x for x in q['unlocked_by'] if (x.get('quest_var'), x['how']) not in have]
            merged[k]['start_sites'] = sorted(set(merged[k]['start_sites']) | set(q['start_sites']))
        else:
            merged[k] = q
    quests = list(merged.values())
    for q in quests:
        by_var[q['var']] = q
        for vv in q.pop('variant_vars', []):
            by_var[vv] = q
    for q in quests:
        q['unlocks'] = []
    for q in quests:
        for x in q['unlocked_by']:
            ov = x.get('quest_var')
            if ov in by_var:
                x['quest'] = by_var[ov]['id']
                if x['how'] != 'with':
                    by_var[ov]['unlocks'].append(q['id'])
        by_log = collections.defaultdict(list)
        for z in quests:
            by_log['%sQuest[%d]' % ('Main' if z['kind'] == 'main' else 'Side', z['log_index'])].append(z['id'])
        by_log = {k2: '/'.join(v2) for k2, v2 in by_log.items()}
        q['checks'] = [by_log.get(re.sub(r'\$(\w+)', lambda m: str(int(m.group(1), 16)), c), by_var[c]['id'] if c in by_var else c) for c in q['checks']]
        q['giver'] = next((s['unit'] for s in q['steps'] if s.get('unit')), None)
        q['area'] = (q['giver'] or {}).get('area')
        q['reward'] = {'gold': sum(s.get('reward', {}).get('gold', 0) for s in q['steps']),
                       'xp': sum(s.get('reward', {}).get('xp', 0) for s in q['steps'])}
    quests.sort(key=lambda q: (q['kind'] != 'main', q['log_index']))
    out = {'source': 'FFERPG 0.9.8.0 war3map.j (decompiled) + war3map.w3u/w3a', 'jobs': list(jobs.values()), 'quests': quests}
    path = os.path.join(ROOT, 'data', 'quests.json')
    json.dump(out, open(path, 'w'), ensure_ascii=False, indent=1)
    print(len(quests), 'quests ->', path)


if __name__ == '__main__':
    main()
