"""Hero + skill icons per job -> data/skills.json, icons into data/icons/<BTNName>.png (64x64).

Jobs and skill ids come from data/quests.json (build_quests.py). Icon paths: hero 'uico' (war3mapSkin.w3u),
ability 'aart' (war3mapSkin.w3a). Map-imported BLPs are converted; stock WC3 icons are appended to
data/icons-missing.txt (fetch as described in README).
Usage: python3 -I scripts/build_skills.py
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w3obj  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = os.path.dirname(HERE)
EXT = os.path.join(ROOT, 'data', 'map', 'extract')
OUT = os.path.join(ROOT, 'data', 'icons')
# Stock icon of the base ability when the map keeps the default art.
BASE_ART = {'AOwk': 'BTNWindWalkOn.blp', 'AEtq': 'BTNTranquility.blp', 'ANch': 'BTNCharm.blp', 'AOhx': 'BTNHex.blp',
            'AUsl': 'BTNSleep.blp', 'Arai': 'BTNRaiseDeadOn.blp', 'ANdr': 'BTNLifeDrain.blp'}
SKIP = {'Hero Modifier Container', 'Upgrade Damage Bonus Dummy', 'Mastery'}


def main():
    wts = open(os.path.join(EXT, 'war3map.wts'), encoding='utf-8-sig', errors='replace').read()
    S = {int(a): b.strip() for a, b in re.findall(r'STRING (\d+)[^{]*\{\r?\n(.*?)\r?\n\}', wts, re.S)}
    res = lambda v: S.get(int(m.group(1)), v) if (m := re.match(r'TRIGSTR_(\d+)', str(v))) else v
    plain = lambda s: re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', str(res(s))).strip()
    uskin = w3obj.parse(os.path.join(EXT, 'war3mapSkin.w3u'))
    udata = w3obj.parse(os.path.join(EXT, 'war3map.w3u'))
    askin = w3obj.parse(os.path.join(EXT, 'war3mapSkin.w3a'), levels=True)
    files = {}
    for root, _, fs in os.walk(EXT):
        for f in fs:
            p = os.path.join(root, f)
            files[os.path.relpath(p, EXT).replace('/', '\\').lower()] = p
    missing = set()

    def icon(path):
        if not path:
            return None
        path = str(path).split(',')[0]
        name = re.sub(r'\.(blp|tga|dds)$', '', path.replace('/', '\\').split('\\')[-1], flags=re.I) + '.png'
        dst = os.path.join(OUT, name)
        if not os.path.exists(dst):
            src = files.get(path.lower()) or files.get(re.sub(r'\.blp$', '.tga', path.lower()))
            if src:
                Image.open(src).convert('RGBA').resize((64, 64), Image.LANCZOS).save(dst, optimize=True)
            else:
                missing.add(name)
        return name

    q = json.load(open(os.path.join(ROOT, 'data', 'quests.json')))
    jobs = []
    for j in q['jobs']:
        t = j['unit']
        um = {**udata.get(t, {}).get('mods', {}), **uskin.get(t, {}).get('mods', {})}
        ids = [a for a in str(um.get('uabi', '')).split(',') + str(um.get('uhab', '')).split(',') if a]
        ids = list(dict.fromkeys(ids + [s['id'] for s in j['skills']]))
        skills = []
        for a in ids:
            m = askin.get(a, {}).get('mods', {})
            nm = plain(m.get('anam', a)).lstrip('!')
            if nm in SKIP or not any(k.startswith('aub1') for k in m):
                continue
            title = plain(m.get('atp11') or m.get('atp1') or nm)
            key = (re.search(r'\(([A-Z])\)', title) or [None, None])[1]
            skills.append({'id': a, 'name': nm, 'title': re.sub(r'\s*(\(.*| - \[.*)', '', title), 'key': key,
                           'icon': icon(m.get('aart1') or m.get('aart') or BASE_ART.get(askin.get(a, {}).get('base')))})
        jobs.append({'name': j['name'], 'unit': t, 'icon': icon(um.get('uico')), 'skills': skills})
    json.dump({'source': 'FFERPG 0.9.8.0 war3mapSkin.w3u/w3a', 'jobs': jobs},
              open(os.path.join(ROOT, 'data', 'skills.json'), 'w'), indent=1, ensure_ascii=False)
    mp = os.path.join(ROOT, 'data', 'icons-missing.txt')
    old = set(open(mp).read().split()) if os.path.exists(mp) else set()
    still = sorted(n for n in old | missing if not os.path.exists(os.path.join(OUT, n)))
    open(mp, 'w').write('\n'.join(still) + '\n')
    print('jobs', len(jobs), 'skills', sum(len(j['skills']) for j in jobs), 'missing stock', len(still))
    for j in jobs:
        print(j['name'], j['icon'], [(s['title'], s['key'], s['icon']) for s in j['skills'] if not s['icon'] or s['icon'] in missing][:9])


if __name__ == '__main__':
    main()
