# fferpg-guide

Data for an optimal play guide of FFERPG (Warcraft 3 map). Source: https://fferpg.fandom.com/wiki/FFERPG_(map)

- `data/fferpg-wiki.md`: the map page + 234 linked pages as plain text (1.7 MB, `# Title` per page), pulled 2026-12-18 through the MediaWiki API in real Chrome (curl gets a Cloudflare 403). Not on the wiki (red links, `missing` in the API): Melania, Liniel, Yukake, Feanor, Huntress.
- `notes-draft.md`: first draft from context-mode (ctx_index + ctx_search). Gaps: per-area level ranges, unlock rules for upper jobs.
- Query the data via context-mode (`ctx_index data/fferpg-wiki.md`, then `ctx_search`), never Read the whole file.

- `data/crafting.json` / `data/crafting-reverse.json`: two-way crafting tree decompiled from map 0.9.8.0 (`scripts/build_crafting.py`), icons in `data/icons/`. See `docs/STATUS.md`.

- `data/wiki/`: everything extracted from map 0.9.8.0 (`scripts/extract_all.py`), see `docs/EXTRACT.md`.

## Web version

- `STAGES.md`: the 7 stages of the slider on `/fferpg/skills` (short lines, `job: <slug>` = job selected for that stage). Job facts (Mở khoá, Mở tiếp, EXP job, Solo, Legendary Master) are `**Label:**` lines under each job in GUIDE section 10; the old job table (section 1.1) now points there.

Searchable mobile page: https://dota-wiki-chi.vercel.app/vi/fferpg (route `/fferpg` in `~/Developer/web/dota-wiki`, Vercel project `dota-wiki`). After editing `GUIDE.md`, run `bun scripts/build-fferpg-guide.ts`, `bun scripts/build-fferpg-skills.ts` (section 10 + `STAGES.md`) then `bun scripts/build-fferpg-refs.ts` in that repo (refs adds the name icons/popovers; skipping it strips them from the whole guide), commit and push (Vercel deploys on push to main).

## Status

- [x] `GUIDE.md`: optimal play guide (Vietnamese), every claim cites a wiki page title (2026-12-18). Sections: 0 summary route, 1 jobs, 2 leveling/map, 3 quests, 4 bosses, 5 gear/farming/NG+, 6 gaps.
- Remaining gaps (wiki has no data; see GUIDE.md section 6):
  - monster levels for Galbados, Ancient Forest, Naga Islands, Dark Dragon Marsh, Icy Realm;
  - the Dark Knight job page (redirect only), Necromancer unlock conflict, Freelancer's "mastered" definition;
  - HP/levels of several secret bosses, how to uncurse Cursed Gear, the BP exchange rate, NG+ stat-gain conflict;
  - job strategy sections are mostly empty. No "Mastery" page in the dump.
