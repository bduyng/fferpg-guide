# Prompt: datamined wiki from the FFERPG map

Paste this to continue. Stage 1 (extract) is done by `scripts/extract_all.py`; start at the first open stage.

> Build a **datamined wiki** of FFERPG 0.9.8.0. Every page is generated from the map's own files; nothing is typed by hand.
>
> **Input**: `data/map/extract/` (unpacked MPQ), `data/wiki/*.json` (extracted), `data/fferpg-wiki.md` (Fandom, 0.9.7.x).
> Read `docs/STATUS.md` and `data/wiki/coverage.json` first. Never dump whole files into chat.
>
> **Rules**
> 1. **Coverage**: every map file is `done`, `skipped` with a reason, or `unhandled`. `unhandled` must be 0.
> 2. **Provenance**: every value keeps `src` (map file, or JASS function:line). Mark each fact `map`, `wiki` or `inferred`.
> 3. **Base-object inheritance**: a field missing from the map is inherited from the stock object `base`. Resolve it from
>    stock SLK/TXT data; without that data write "inherited from <base>", never a guess.
> 4. **Loot tables**: publish weight, percent and the modifiers, not just "drops X".
> 5. **Program slicing**: for rules that exist only in code, start from the call that has the effect (`CreateItem`,
>    `UnitAddAbility`, `SetUnitState`) and walk back to its conditions, trigger event and tables, including hashtables and
>    arrays, not only literal ids.
> 6. **Entity resolution**: one page per thing. Merge id copies (`f0xx`/`q0xx` gear copies, `BAZAAR ` shop copies) and match
>    wiki names to map ids; list the pairs that could not be matched.
> 7. **Referential integrity**: every id a page links to exists. Report dangling ids.
> 8. **Version diff**: where map and wiki disagree show both, map value first.
> 9. **Unused content**: things with no source or reference go on an "Unused / unknown" page, labelled as "no reference found",
>    not "unused".
>
> **Stages** (each ends with its count check and a commit)
> 1. Extract: objects, art, terrain, placements, loot, shops, script text. *(done)*
> 2. Resolve: stock base data, merge id copies, join units ↔ areas ↔ drops ↔ abilities ↔ quests ↔ recipes.
> 3. Map: tiled interactive map (`terrain.png` + bounds in `terrain.json`), layers for monsters, bosses, NPCs, shops, chests, travel points.
> 4. Pages: Monster, Boss, Item, Skill, Buff, Job, Area, Quest, NPC/Shop, Mechanics, Commands, Gallery, Unused. Vietnamese text, English names.
> 5. Verify: 20 random facts traced from page back to the map; dangling links 0; compare with the wiki and list conflicts.
>
> **Done when**: each named item, monster and placed NPC has a page or a listed reason why not, and `coverage.json` has no unhandled file.

## Output of stage 1 (`data/wiki/`)

| File | Content |
| --- | --- |
| `units` `items` `abilities` `buffs` `upgrades` `destructables` `doodads` `.json` | every changed field, tooltips resolved, `base` id |
| `monsters.json` | drop table per monster type (slot, share, base chance per kill, Bribe item) |
| `loot-tables.json` `item-grants.json` `shop-stock.json` `item-tables.json` | special drops, script rewards with their conditions, shops, fishing/digging/forge/arena tables |
| `item-sources.json` | item → every known source |
| `placed-units.json` `placed-doodads.json` `regions.json` `terrain.json` | positions, levels, inventories, 716 regions with the functions that use them |
| `terrain.png` `map-units.png` `art/` (gitignored, rebuilt by the script) | rendered map, 846 decoded images |
| `assets.json` | image/model/audio manifest with `used_by` |
| `script-text.json` `commands.json` `constants.json` | in-game text, chat commands, game constants |
| `coverage.json` | status per map file, plus gaps |

## Known gaps

- Stock data is not on this machine: some monsters have only a raw id (`nspg`…) and inherited stats such as level are empty.
  Fix: `UnitUI/UnitBalance/UnitStrings/AbilityData` from a WC3 install.
- Models: only textures and animation names are listed; geometry is not rendered.
- `ItemTable00000x` drops are not bound to a source; script grants inside helper functions have no killer.
- Items reported without a source mean "no source found by these parsers".
