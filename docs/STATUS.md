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

## Done: quest list + quest graph + counter jobs (map 0.9.8.0, 2026-12-20)
Goal (user, 2026-12-20): list every quest, how quests relate, and which job counters each quest boss (inferred where needed).
- Done: `scripts/build_quests.py` → `data/quests.json` (94 quests: 21 main incl. duplicate log #7 Dark Knight/Necrophobe, 73 side; Save Timmy alt define merged as variant). `scripts/quests_md.py` writes GUIDE section 9 (re-run after the JSON changes).
- Method: quest engine `Quest_Define` + `Quest_AddStep/Hunt/Deliver` (step comments `// n. ...` name the trigger of custom steps; NPC of custom steps = `Unit_PlayersNearby(udg_TalkRange, gg_unit_X)` in that trigger). Relations = backward walk of call/trigger graph (callers incl. `ExecuteFunc("..")`, trigger Enable/Execute) from `Quest_MakeAvailable/Start` until a step hook / `Quest_StepDone` of another quest (`step`), another quest's start site (`with`), single-quest module (`module`), `Trig_QuestCount_Milestones` (`story-count` N), TEpilogue, TStorySkip*. Per start site only the nearest edges are kept.
- Bosses: Kill steps, `udg_BossUnits` adds (gg_unit or udg var ← last created unit type) in the quest's module/step triggers, plus boss libraries whose triggers the quest module fires (transitive). Talk NPCs filtered out. Elements from Weakness/Resistance/Immunity/Absorption abilities (`uabi`/`uhab` + `UnitAddAbility`), weak = +30%.
- Job elements (inferred): tooltip "X damage" / "X Spell" headers + `udg_DamageElement=n` inside library T<SkillName>. Holy/Dark are not damage-engine elements. Weak spots: summons (Ifrit/Shiva) have no element in tooltip; Archer "fiery arrows" not tagged.
- Spot-check vs wiki: Kill Elmdor, Phoenix, Wendigo Hunt, Harpy Hunt, Dragon Hunt, Brothers prereq match; Lady Nashj/Brothers rewards 3000/2500 in map vs 2000/2000 wiki.
- Gaps: bosses of early story quests (Find Mid/Stop Cid/Necrophobe, Cid Berserk) live in story modules not linked; stock WC3 hunt units show raw ids (nspg, nogr...); area = nearest of 13 travel waypoints.
- Web: https://dota-wiki-chi.vercel.app/vi/fferpg/quests (dota-wiki commit dffd10a; data via `bun scripts/build-fferpg-quests.ts` after re-running build_quests.py). Checked live: 94 cards, `?quest=<id>` selects a quest and shows the chain tree.
- Nits open: chain tree "Cần trước" repeats ancestors reached by several paths (no dedupe); clicks in a hidden browse tab do nothing, test with DOM click or a keepVisible tab.

## Done: hero skills explained in Vietnamese (2026-12-20)
- `GUIDE.md` section 10 "Skill từng job": one `###` per job (23: 22 map heroes + Freelancer), skills in English, explanation in Vietnamese, numbers from map 0.9.8.0 tooltips (`war3map.w3a`/`war3mapSkin.w3a` + `.wts`, levels 1-10+MASTER / ult 1-5+MASTER), "Wiki ghi" where the wiki (0.9.7.x) differs. Linked from section 1 and TOC.
- Discord #patch-notes skill changes noted with message links in the section intro: talents (Priest only, 12 talents in 4 rows, text from `war3map.j` `TalentName/TalentText`), Dragoon replaces Lancer in map hero list, Thief ult 1000 Cuts replaces Thievery.
- Gotchas: some map tooltips have stale levels copied from other skills (e.g. Assault/Tornado/Trance L7-11, Dual Wield L2-11); those levels were skipped. Dark Knight is map-only (no wiki page). Legendary Mastery tasks only written for Squire (extract stopped at that heading).
- Web data rebuilt in `~/Developer/web/dota-wiki` (172 chunks).
- Own page `/fferpg/skills` (dota-wiki `src/routes/fferpg_.skills.tsx`, data `bun scripts/build-fferpg-skills.ts`): job avatars + skill icons from `scripts/build_skills.py` -> `data/skills.json`. Stock WC3 icons not in the map were fetched from warcraft.wiki.gg `Special:FilePath/<BTN>.png` via the browse tab (rate-limited: ~1 request / 2.5s). Drakesbane (Dragoon W) has no icon (base AHsw, default art unknown). Dark Knight listed under Special (tier unknown).
- WC3 look (2026-12-20): textures from wc3ui.banteg.xyz `/assets` BLPs (paletted BLP1; Pillow drops alpha, decode by hand), backdrop borders = 8 pieces in a row (L,R,T,B,TL,TR,BL,BR; top/bottom rotate 270) turned into 9-slice PNGs in dota-wiki `public/fferpg/ui/`, CSS `.wc3-*` in `src/styles.css`. Hero grid fixed at the bottom, command card + tooltip on top.
- Open: Legendary Mastery special task per job could be added from the wiki pages; re-check talents when other jobs get them.

## Done: WC3 UI on all FFERPG pages (2026-12-20)
- Shared kit `src/components/wc3.tsx` in dota-wiki (Wc3Page/Panel/Tooltip/Button/IconButton/CommandCard/Gold/EditBox) + `.wc3-*` CSS in `src/styles.css`; textures in `public/fferpg/ui/`.
- Skills page: 4x3 command card (QWER row 1, Innate slot 6, Ult slot 7, extras row 3), fixed-height tooltip (no flicker), hero bar fixed at bottom, no scroll on job change. Quests + crafting restyled, gold shown with the tooltip coin.
- Open: Friz Quadrata may lack Vietnamese glyphs in headings (browser falls back per glyph; check); crafting page still shows the EN/VI switcher; only 21/94 quests have icons.

## Done: full map extraction, stage 1 of the datamined wiki (2026-12-22)
- `python3 -I scripts/extract_all.py` -> `data/wiki/` (files, known gaps and the prompt for the next stages: `docs/EXTRACT.md`).
- Monster drops found: `udg_MonsterDataHash` (Trig_MonsterData_Init_1..4), index -> item through `Item_IdFromIndex`. Base 20% per kill, then slot 2/3/4 = 65/25/10% (wiki text states the same split). This closes the open "enemy drop tables" item of the crafting section, except the link to areas.
- Binary formats: w3e v12 = 8 bytes per point (6-bit tile, 16-bit flags); both .doo files are v13 (skin id at +36).
- Next: stage 2 (stock base data, merge id copies, join units with areas).

## Done: visual wiki pages (2026-12-22)
- Web (`~/Developer/web/dota-wiki`): `/fferpg/map` (shops + stock + prices, job shrines, travel points, NPCs, crates; `?p=<point>`), `/fferpg/items` (788 items, icon, tooltip, where to buy with a mini map, monster drops; `?item=<slug>`), `/fferpg/skills` (command card in the real cells, job stats with a level slider).
- Rebuild: `python3 -I scripts/stock.py` (once), `python3 -I scripts/build_web.py`, then `bun scripts/build-fferpg-visual.ts` in dota-wiki.
- Real command card (abpx/abpy or stock Buttonpos, same for all 22 jobs): Q W E R = bottom row, Ult T = middle row 2nd, Innate D = middle row 3rd.
- Stock WC3 data: `scripts/stock.py` (public repo MatthewMarinets/war3-ap-maps: 2.0, plus 1.30.4 for rows 2.0 lacks). Names 274 of 275 monsters; job STR/AGI/INT + ATK equal the wiki for all 20 jobs it covers.
- Stock icons: ofeerist/PeonRogue-2 through media.githubusercontent.com (raw. returns Git LFS pointers).
- HP/MP use stock constants (25 HP per STR, 15 MP per INT; not in the map's Misc file), not checked in game. "gần X" = nearest travel point, not a real area.
- Open: `later` shop items (added by script) have no unlock condition shown; 38 items have no icon; monsters/bosses are not on the map (most are spawned by script).
- The three pages above are pushed and live (dota-wiki fa4a098).

## Done: monsters and bosses on /fferpg/map (2026-12-22)
- Web (`~/Developer/web/dota-wiki` 08a6da6, pushed): layers "Quái" (9 spawn zones + fixed camps) and "Boss" (93); `?p=zone-<n>`, `?p=m-<unit id>`; search by monster/boss name (also proper names such as Chaos); "Quái rơi" rows on `/fferpg/items` open the map. Checked at 1000 px and 390 px.
- Data: `python3 -I scripts/spawns.py` -> `data/wiki/spawns.json` (each entry has its `war3map.j` line), then `scripts/build_web.py` -> `data/web/monsters.json`, then `bun scripts/build-fferpg-visual.ts`. Rebuild from scratch: run `scripts/stock.py` first (it now also fetches the 1.30.4 icon paths).
- How the map spawns: `udg_SpawnRectHash` = zone rects, `udg_SpawnDataHash` rows 3/4 = day/night unit pools with weights. Zone 8 switches to pool 10 while `udg_HellSpawnsActive`; killing Zeromus adds units to the pools. Hunts: `udg_HuntData`. Arena teams: `udg_GameStateHash`, fought at rects 044/045.
- Coverage of the 275 monsters in monsters.json: 269 have a place (12 of them only in the Arena; Dark Flan can also be fished up, next to the fisher).
- No position, 6: Makrura Prawn, Makrura Pooldweller, Sea Turtle Hatchling, Giant Sea Turtle, Dark Goblin Trapper, Dark Goblin Berserker. They have a drop table but no pool, placement, create call or summon ability in the script uses them. Listed on the page under "Quái" with the reason.
- Not from a script name: zone names 3, 5, 6, 8, 9 are matched by rect position to the wiki page "Locations" (1, 2, 4, 7 are named by their loot essence).
- Approximate: Baba Yaga (appears next to the hero who kills Adria). Tainted Cúchulainn also appears in the True Ice Age ending at the spot of the dying unit; only the Arena is shown.
- Gaps: 65 of 93 bosses have no element counter data in `quests.json`; 9 bosses have no quest and no hunt; most hunt bosses are not in the drop table (their drops are given by triggers, see item-sources.json).
- `vitest run` in dota-wiki fails at startup (`defineCacheKeyGenerator is not a function`, dependency mismatch); the repo has no test files.

## Done: linked names in texts (2026-12-22)
- dota-wiki d8eb923 (pushed): items, monsters/bosses, places, NPCs/shops, quests, jobs and skills named in the guide, quests, skills and item tooltips are links with their icon. Mouse/keyboard: popover with a small map; touch or < 640 px: bottom sheet. Code: `src/components/FferpgRefs.tsx` (events), `FferpgRefCard.tsx` (content, lazy).
- Names are put in the data at build time: run `bun scripts/build-fferpg-refs.ts` LAST, after any other `build-fferpg-*.ts` (those overwrite the links). `TOP=1` prints the one-word names it linked; add wrong ones to `COMMON`.
- Not linked on purpose: ordinary words that are also names (Weapon, Heal, Mana, Bomb, Link...), headings, citations. One-word skill names only inside their own job's text. No map for jobs, skills, items with unknown source, and quests without giver or boss.
- Gotcha: React 19 rebuilds inline `dangerouslySetInnerHTML` on every render; use `Html` from `wc3.tsx`.
- Open: the crafting page has no linked names; "Ultima" as a skill name links to the boss.

## Done: WC3 console on /fferpg/skills (2026-12-22)
- dota-wiki 765ccb6 (pushed): fixed bottom console in the in-game layout the user sent: minimap (shrines that offer the job) | page buttons | portrait + HP/MP | name, level bar (drag, 1-99), stats | jobs in the inventory slot | command card. `src/components/FferpgConsole.tsx` (replaces FferpgHeroStats), CSS `.wc3-console*`. Skill text and search are above it.
- Layouts: >= 1260 px one row; 820-1259 minimap + jobs as a row; 700-819 no minimap; < 700 stacked (365 px high); viewport under 600 px high: not fixed.
- The bone frame is drawn with CSS gradients: the original UndeadUITile textures were not found in a public source. With the user's own WC3 files they could replace `--bone`, `::before` and the pillars.
- Gaps: Freelancer has no stats or icon in the data; Dark Knight and Necromancer are not sold at any shrine.
- Font (97e4353): the console uses only Friz Quadrata, regular weight, English labels, because the font lacks most Vietnamese letters. Vietnamese texts outside the console keep their current font (user's choice).

## Done: job leveling order + items worth crafting (2026-12-22)
- `GUIDE.md` section 11 (live on /vi/fferpg, dota-wiki commit 7026e21). Sources: guide sections 1/5/8, Discord search (Q&A/general), wiki page "Guide for Inferno Mage-only Walkthrough" (not in `data/fferpg-wiki.md`; fetched via API in browse, Power Leveling = Ruby Dragons ~170k EXP/fight, v0.9.7.3).
- Discord search works through the UI search box in tab `discord-fferpg` (`click({force:true})`, results `[aria-label="Search Results"] [class*="searchResult_"]`).
- Open: verify Easy vs Normal EXP speed and 170k/fight on 0.9.8.0.

## Done: stage slider + job facts on /fferpg/skills (2026-12-22)
- `STAGES.md` (7 stages) -> slider above the panel on `/vi/fferpg/skills?stage=n` (drag bar, ‹ ›, swipe the text); picking a stage selects its `job:`. dota-wiki commit 48c75f2.
- GUIDE section 1.1 job table removed; its unlock / next / EXP / solo / Legendary facts are `**Label:**` lines per job in section 10, shown as a fact list on the skills page.
- Gotcha: "Summoner's Horn" links "Summoner" (job) since the horn is not in the refs list.
- Open: user wants all guide info in one interactive page; next candidates: fold sections 0 and 11 into stages, then decide what of the long guide page stays.
