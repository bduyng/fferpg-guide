"""Icons for every item in data/crafting.json -> data/icons/<BTNName>.png (64x64).

Map-imported BLPs are converted with Pillow. Stock WC3 icons are not in the map: their names go to
data/icons-missing.txt; fetch them from warcraft.wiki.gg (Classic PNG) through a real browser
(curl gets a 403), see README. Adds `icon` (file name) to each item in crafting.json.
Usage: python3 -I scripts/icons.py
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w3obj  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = os.path.dirname(HERE)
EXT = os.path.join(ROOT, 'data', 'map', 'extract')
OUT = os.path.join(ROOT, 'data', 'icons')


def main():
    os.makedirs(OUT, exist_ok=True)
    cpath = os.path.join(ROOT, 'data', 'crafting.json')
    c = json.load(open(cpath))
    skin = w3obj.parse(os.path.join(EXT, 'war3mapSkin.w3t'))
    files = {}
    for root, _, fs in os.walk(EXT):
        for f in fs:
            p = os.path.join(root, f)
            files[os.path.relpath(p, EXT).replace('/', '\\').lower()] = p
    missing, converted = set(), 0
    for iid, it in c['items'].items():
        path = skin.get(iid, {}).get('mods', {}).get('iico')
        if not path:
            continue
        name = re.sub(r'\.(blp|tga|dds)$', '', path.replace('/', '\\').split('\\')[-1], flags=re.I) + '.png'
        it['icon'] = name
        dst = os.path.join(OUT, name)
        if os.path.exists(dst):
            continue
        src = files.get(path.lower()) or files.get(re.sub(r'\.blp$', '.tga', path.lower()))
        if src:
            Image.open(src).convert('RGBA').resize((64, 64), Image.LANCZOS).save(dst, optimize=True)
            converted += 1
        else:
            missing.add(name)
    json.dump(c, open(cpath, 'w'), indent=1, ensure_ascii=False)
    still = sorted(n for n in missing if not os.path.exists(os.path.join(OUT, n)))
    open(os.path.join(ROOT, 'data', 'icons-missing.txt'), 'w').write('\n'.join(still) + '\n')
    print('converted', converted, 'missing stock', len(still), 'no icon field', sum(1 for i in c['items'].values() if 'icon' not in i))


if __name__ == '__main__':
    main()
