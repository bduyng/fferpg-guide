# Status

## Done
- `GUIDE.md`: Vietnamese guide from the wiki (see README Status for wiki gaps).
- Web version: https://dota-wiki-chi.vercel.app/vi/fferpg (route `/fferpg` in `~/Developer/web/dota-wiki`).

## Findings from the FFERPG Discord (not on the wiki)
Server: FFERPG, https://discord.com/channels/937987376008024104 (user is logged in in Chrome; browse tab id `discord-fferpg`, kept open).
- The current dev build (continuing Karifean's map) has a new "forsaken" inventory, based on WC3's native Forsaken UI: a backpack with an **Equipment** tab and gear slots (weapon, armor, trinket, ring, gloves, boots, offhand, helmet).
- Item pickup order: gear auto-equips → hero 6 slots → backpack. Potions/food never go into gear slots.
- Bug: the item fails to convert to forsaken gear → drop it and pick it up again. Items can't move from backpack to hero directly: drop, switch backpack to the Equipment tab, pick up.
- Dev tests on classic 1.29.2. Reforged also runs custom maps; Forsaken Kingdom is only needed for the campaign.
- There is a `-damagetext off` command fix (r11) and "custom hotkeys" for the backpack (mentioned, not yet looked up).

## Done: fast item use on Reforged (2026-12-20)
- `GUIDE.md` section 7 "Dùng item nhanh trên Reforged (hotkey)", each fact linked to a Discord message; web data regenerated and pushed in `~/Developer/web/dota-wiki`.
- Key facts: map has no command for the 6 hero slots (rebind in Reforged Options → Hotkeys; default numpad). Map keys: skills QWERDT, weapon/offhand F/G (`-gearhotkeys x x`), backpack B, teleporter Esc/A/D. Keep potions/tomes in the 6 hero slots; "Move to Hero" button.
- Gotchas: `-gearhotkeys` reported not working (ptr 2026-12-11, maybe classic only); alt-tab breaks it, change job and back. Patch-notes channel id 1558547038319157331, Q&A 937987453904637993, general 938178960750161991.
- Unverified: Reforged Quick Cast for items; exact `-hotkey x l` syntax (dev's shorthand).

## Done: two-way crafting tree from map 0.9.8.0 (2026-12-20)
- Map from Discord #map-download (msg 1580088547145293878) in `data/map/` (gitignored). Not protected: MPQ v1, all 944 files extract; only `Units\UnitSkin.txt` was ever encrypted (ElDarkRevenger, general 2026-09-17). `war3map.j` is decompiled JASS with readable names and item-name comments.
- Scripts: `scripts/mpq.py` (MPQ reader), `scripts/w3obj.py` (w3t/w3u parser), `scripts/build_crafting.py` → `data/crafting.json` + `data/crafting-reverse.json`, `scripts/icons.py` → `data/icons/*.png`.
- Names/tooltips are in `war3mapSkin.w3t` + `war3map.wts` (not `war3map.w3t`). Recipe sources in JASS: `Recipe_InitTables` (curse scrolls + cooking), `Trig_Bazaar_Recipes_Actions` (hashtable: key1 n parts, key2 n results, (qty, material idx) pairs, then result idx/charges), `Trig_Forge_Bali_Init_Actions`, `Trig_Loki_Reforge_Offer_Actions`, `Trig_Book_TransformGem_Actions`, `Trig_Item_Upgrade_*`, `Trig_Materia_Altar_Ritual_Actions`, `Trig_Celestium_Trade_Actions`.
- Icons: 101 from map BLPs (Pillow), 151 stock WC3 icons from warcraft.wiki.gg `Special:FilePath/<BTN>.png` fetched in real Chrome (curl 403, Cloudflare). Missing: 2 stock (`data/icons-missing.txt`) + 36 items with no `iico` (use base-item default, needs game data).
- GUIDE section 8; web page live at https://dota-wiki-chi.vercel.app/vi/fferpg/crafting (route `src/routes/fferpg_.crafting.tsx` in `~/Developer/web/dota-wiki`, data via `bun scripts/build-fferpg-crafting.ts`, commit d19d143).
- Browser testing gotcha: browse clicks do nothing in a background (hidden) tab; open the test tab with `keepVisible`.
- Gotchas: gear level/class are often inherited from base items (absent in w3t) — inferred from tooltip type; Loki/Celestial candidate lists are marked `approx`. Item `ihtp` ("life") is the gear tier used by Loki/Bali.
- Open: item drop sources only as JASS trigger names (`sources.script`); enemy drop tables not mapped to monsters/areas.

## Open: quest list + quest graph + counter jobs (map 0.9.8.0)
Goal (user, 2026-12-20): list every quest, how quests relate (prerequisites / unlocks / chains, NPC, area, rewards), and for each quest's boss or hard fight which job/hero counters it, where the data supports it.
- Source of truth: the decompiled map script `data/map/extract/war3map.j` (gitignored; if missing, download the map as in the crafting section and run `python3 -I scripts/build_crafting.py` once, which extracts it). 59 `Quest*_Define` functions, ~755 `Quest*` / `Trig_Quest*` functions. Item names via `scripts/w3obj.py` + `war3mapSkin.w3t` + `war3map.wts` (see `build_crafting.py`); unit names in `war3mapSkin.w3u`.
- Read large files only via ctx_execute printing matches. Cross-check with GUIDE section 3 (quests) and 4 (bosses) and the wiki dump `data/fferpg-wiki.md` (ctx_index, never Read whole).
- Counters: from boss abilities/elements/resistances in the map (`war3map.w3u`, `war3map.w3a`, boss triggers) vs job skills/elements (GUIDE section 1); label anything inferred as such.
- Output: `scripts/build_quests.py` → `data/quests.json` (quest → giver, area, requirements, steps, rewards, unlocks, boss, counters, evidence function); GUIDE section 9 in Vietnamese; web page like `/fferpg/crafting` (e.g. `/fferpg/quests` with search + dependency graph/tree) in `~/Developer/web/dota-wiki`, pattern: `scripts/build-fferpg-crafting.ts` + `src/routes/fferpg_.crafting.tsx`. Browse test tabs need `keepVisible` (clicks do nothing in hidden tabs).
Done when: quests.json from the map, spot-checked against ≥5 wiki quest pages, GUIDE section 9, web page live and pushed, this file updated.
