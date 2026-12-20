"""Write GUIDE.md section 9 (quest list + graph + counters, Vietnamese) from data/quests.json.

Usage: python3 -I scripts/quests_md.py   (replaces everything from '## 9.' to the next '## ' heading or EOF)
"""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = json.load(open(os.path.join(ROOT, 'data', 'quests.json')))
Q = {q['id']: q for q in d['quests']}
HOW = {'step': 'xong bước của', 'with': 'mở cùng lúc khi bắt đầu', 'module': 'code của', 'story-count': 'sau khi xong N quest cốt truyện',
       'epilogue': 'mở lại ở Epilogue', 'story-skip': 'mở khi bỏ qua cốt truyện (story skip)', 'ending': 'ending'}
EL = {'Fire': 'Lửa', 'Ice': 'Băng', 'Thunder': 'Sét', 'Water': 'Nước', 'Earth': 'Đất', 'Wind': 'Gió', 'Omni': 'mọi hệ', 'Non-Elemental': 'vật lý/không hệ'}


def who(u):
    if not u:
        return '—'
    return f"{u['proper']} ({u['name']})" if u.get('proper') else u.get('name', u.get('ref', '—'))


def req(q):
    out = []
    for x in q['unlocked_by']:
        if x.get('quest'):
            out.append(f"{HOW[x['how']]} **{Q[x['quest']]['name']}**" if x['how'] != 'step' else f"xong **{Q[x['quest']]['name']}**")
        elif x['how'] == 'story-count':
            out.append(f"sau {x.get('count')} quest cốt truyện")
        elif x['how'] not in ('story-skip',):
            out.append(HOW[x['how']])
    return '; '.join(dict.fromkeys(out)) or 'có sẵn / sự kiện trên map'


def boss_line(b):
    el = b['elements']
    parts = []
    for k, lab in (('weak', 'yếu'), ('resist', 'kháng'), ('immune', 'miễn'), ('absorb', 'hút')):
        if el.get(k):
            parts.append(lab + ' ' + '/'.join(EL.get(e, e) for e in el[k]))
    hp = f", {b['hp']:,} HP" if isinstance(b.get('hp'), int) and b['hp'] > 10 else ''
    jobs = sorted({j for c in b['counters'] if c['kind'] == 'weak' for j in c['jobs']})
    cnt = f" → job khắc chế (suy luận): {', '.join(jobs)}" if jobs else ''
    if any(c['kind'] == 'magic_reduction' for c in b['counters']):
        cnt += ' · có "Magicdamage Reduction" → ưu tiên sát thương vật lý (suy luận)'
    nm = f"{b['proper']} ({b['name']})" if b.get('proper') else (b['name'] + (' [unit gốc WC3]' if b.get('stock') else ''))
    return f"{nm}{hp}{'; ' + ', '.join(parts) if parts else ''}{cnt}"


L = ['## 9. Danh sách quest, quan hệ quest và job khắc chế boss (từ file map 0.9.8.0)', '',
     'Nguồn: `war3map.j` (JASS đã decompile) của map 0.9.8.0, mỗi quest là một lệnh `Quest_Define` của quest engine. '
     'Dữ liệu đầy đủ: `data/quests.json` (`scripts/build_quests.py`). Trang web: /fferpg/quests.', '',
     '- **Điều kiện mở** lấy bằng cách lần ngược đồ thị gọi hàm/trigger từ chỗ quest được mở (`Quest_MakeAvailable`/`Quest_Start`) tới bước của quest khác. '
     'Nhiều điều kiện = một trong các đường (thường là bản Epilogue/NG+ mở lại).',
     '- **Khu vực** = waypoint gần nhất với vị trí NPC đặt trên map (suy luận, chỉ để định hướng).',
     '- **Boss**: unit của bước Kill, unit bị đưa vào `udg_BossUnits` trong module của quest, và module boss mà quest kích hoạt. '
     'Hệ yếu/kháng đọc từ ability Weakness/Resistance/Immunity/Absorption mà damage engine dùng (yếu: +30% sát thương).',
     '- **Job khắc chế = suy luận**: job có skill gây sát thương đúng hệ boss yếu (hệ của skill đọc từ tooltip "X damage" và code skill). '
     'Không tính gear/enchant/materia.', '',
     '### 9.1 Main chain', '', '| # | Quest | NPC giao | Khu vực | Mở khi | Thưởng | Boss |', '|---|---|---|---|---|---|---|']


def row(q):
    a = (q['area'] or {}).get('near_waypoint') or '—'
    r = f"{q['reward']['gold']:,}g / {q['reward']['xp']:,} xp" if q['reward']['gold'] or q['reward']['xp'] else '—'
    bs = ', '.join(dict.fromkeys((b.get('proper') or b['name']) for b in q['bosses'] if 'hunt' not in b['why'])) or '—'
    return f"| {q['log_index']} | {q['name']} | {who(q['giver'])} | {a} | {req(q)} | {r} | {bs} |"


for q in d['quests']:
    if q['kind'] == 'main':
        L.append(row(q))
L += ['', '### 9.2 Quest phụ', '', '| # | Quest | NPC giao | Khu vực | Mở khi | Thưởng | Boss |', '|---|---|---|---|---|---|---|']
for q in d['quests']:
    if q['kind'] == 'side':
        L.append(row(q))

L += ['', '### 9.3 Chuỗi quest (A → B: xong A thì mở B)', '']
for q in d['quests']:
    if q['unlocks']:
        L.append(f"- **{q['name']}** → " + ', '.join(Q[u]['name'] for u in dict.fromkeys(q['unlocks'])))

L += ['', '### 9.4 Boss và job khắc chế', '']
for q in d['quests']:
    bs = [b for b in q['bosses'] if 'hunt' not in b['why']]
    hunt = [b for b in q['bosses'] if 'hunt' in b['why']]
    if not bs and not hunt:
        continue
    L.append(f"**{q['name']}**")
    for b in bs:
        L.append('- ' + boss_line(b))
    if hunt:
        els = {}
        for b in hunt:
            for k in ('weak', 'resist', 'immune', 'absorb'):
                for e in b['elements'].get(k, []):
                    els.setdefault(k, set()).add(e)
        s = '; '.join(f"{lab} {'/'.join(EL.get(e, e) for e in sorted(els[k]))}" for k, lab in (('weak', 'yếu'), ('resist', 'kháng'), ('immune', 'miễn'), ('absorb', 'hút')) if k in els)
        jobs = sorted({j for b in hunt for c in b['counters'] if c['kind'] == 'weak' for j in c['jobs']})
        L.append(f"- Mục tiêu săn ({len(hunt)} loại): {s or 'không có hệ đặc biệt'}" + (f" → job (suy luận): {', '.join(jobs)}" if jobs else ''))
    L.append('')

L += ['### 9.5 Hệ của skill job (đọc từ tooltip/code, suy luận)', '']
for j in d['jobs']:
    sk = [s['name'] + (f" ({'/'.join(EL[e] for e in s['elements'] if e in EL)})" if s['elements'] else '') for s in j['skills']]
    L.append(f"- **{j['name']}**: " + ', '.join(sk))
L += ['', '### 9.6 Đối chiếu wiki (spot-check)', '',
      '- Khớp: Kill Elmdor (Biggs, 1500g/1500xp), Phoenix (Alma, 2000/2000), Wendigo Hunt (Ward, 6000g/5000xp), Harpy Hunt (Caroline, 1500/1500), Dragon Hunt (8000/8000), Brothers mở sau Kill Elmdor.',
      '- Lệch (map mới hơn wiki): Lady Nashj và Brothers thưởng 3000g/2500xp trong map, wiki ghi 2000/2000.',
      '- Main quest có nhiều bước "custom" (cinematic), boss của Find Mid/Stop Cid/Necrophobe... nằm trong module cốt truyện chưa gắn được tự động; xem mục 4 (Boss).', '']

g = os.path.join(ROOT, 'GUIDE.md')
t = open(g, encoding='utf-8').read()
m = re.search(r'^## 9\..*?(?=^## |\Z)', t, re.S | re.M)
t = (t[:m.start()] + '\n'.join(L) + '\n' + t[m.end():]) if m else t.rstrip('\n') + '\n\n' + '\n'.join(L) + '\n'
open(g, 'w', encoding='utf-8').write(t)
print('section 9:', len(L), 'lines')
