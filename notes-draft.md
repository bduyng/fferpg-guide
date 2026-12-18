# FFERPG play-guide notes (from `fferpg-wiki`)

## 1. Job tiers and unlocks
- **Tiers** (page *Jobs*):
  - T1: Squire, Chemist
  - T2: Knight, Archer, Wizard, Priest
  - T3: Monk, Thief, Summoner, Time Mage
  - T4: Lancer, Geomancer, Mediator, Oracle
  - T5: Samurai, Ninja, Calculator, Prophet
  - T6: Holy Swordsman, Sorcerer
  - Special: Freelancer
  - The wiki nav template also lists Dark Knight and Necromancer in T6.
- **Changing jobs:** you must stand near a Shrine of Battle or Shrine of Magic (*Jobs*).
- **Advancing:** you unlock higher jobs by reaching set levels in earlier jobs (*Jobs*).
- **Squire** (*Squire*): the starting job. Squire Lv8 unlocks Knight and Archer. Squire Lv15 is needed for Holy Swordsman.
- **Archer** (*Archer*, Unlock: Lv8 Squire):
  - Archer Lv8 unlocks Thief.
  - Archer Lv8 is also needed for Geomancer.
  - Archer Lv15 is needed for Holy Swordsman.
- **Priest** (*Priest*, Unlock: Lv8 Chemist):
  - Priest Lv8 unlocks Time Mage.
  - Priest Lv8 is also needed for Mediator.
  - Priest Lv15 is needed for Sorcerer.
- **Holy Swordsman** (*Holy Swordsman*): level all previous Warrior jobs to 15. This also gives the Warlord title, which adds +10 base Str and Agi to all jobs.
- **Titles and Chronicles** (*Experience*):
  - 3 jobs at Ultimate Master doubles quest rewards.
  - 8 jobs at Ultimate Master triples them.
- **Gap:** I did not retrieve the unlock rules for Monk, Summoner, Lancer, Samurai, Ninja or the other upper jobs. Each job's own page lists them.

## 2. Leveling route
- **Gap:** the searched chunks had no per-area level-range table, so I can't give data-backed level ranges per area. The wiki has per-area *Locations* pages that I didn't surface. The route below is ordered by the quest chain and by the areas the pages name.
- **Kalm and Guardia Forest** (*Guardia Forest*, *Find Mid*):
  - Start here.
  - Monster loot: wolf fangs, spider legs, goblin parts, Triton heads.
  - Nearby areas: Kalm, Northern Mountains, Central Islands, Barrens, Farm.
- **Kalm and Guardia Forest follow-ups:** the Hunt Club's *Arachnophobia* quest unlocks the Rare Game Hunts, which are given by Kollin.
- **Then** the Barrens, Farm and Central Islands, then the Northern Mountains. These are only listed as adjacent areas.
- **Mid-game, Lothlorien and Naga Island** (*Bestiary*): the main chain leads here via *Night Elves*. Yukale is the Lothlorien boss and Leviathan is the Naga Island boss.
- **Endgame farming** (*Experience*): the page names four fast-leveling methods.
  - Dark Dragon Marsh mobs, killed with lightning or wind damage. Storm Lance and Tempest Arrows are named as good fits.
  - Quest grinding on Eternity difficulty.
  - BP conversion through the Battle Arena.
  - Beating Valfodr at level 99 (his 5th battle), which doubles Arena BP gain.
- **New Game Plus** (*New Game Plus*): keep a backup save, and use a strong character to lend Firefly and cast Save the Queen on the NG+ character.

## 3. Key early quests and bosses
- **Main chain** (*Quests* nav): Find Mid → Find Artifact → Stop Cid → Ao Madoushi → Eye of Jenova → Night Elves → Dark Knight → World Liberation → End of Zodiac Age → Advent of Ice Age.
- **Find Mid** (*Find Mid*):
  - Start: talk to Cid.
  - Task: kill the Bandit Leader and free Mid from the cage southwest of the Guardia Forest Waypoint.
  - Reward: 1000 EXP (3500 in Eternity).
  - Unlocks: the gates of Kalm, Find Shimmerweed, Wolf Fangs, Arachnophobia and Naisha.
  - Find Artifact starts automatically.
- **Find Artifact** (*Find Artifact*): kill the Dark Goblin Chieftain in the southwest of Guardia Forest. He is south of Mid's cage and north of Nilrem. Turning it in starts Stop Cid. No EXP or gold.
- **Find Shimmerweed** (*Find Shimmerweed*):
  - Optional, from Elena near the Kalm Waypoint.
  - Pick Shimmerweed in the far west of Guardia Forest, northeast of Mid's cage.
  - Reward: 300 EXP and 400 gold.
  - The plant is a cooking ingredient and regrows after 3 minutes.
- **Nilrem, the Necromancer** (*Guardia Forest*, *Bestiary*):
  - First boss, in the southwest of Guardia Forest.
  - He is level 20, with 3481 HP and 4710 MP. He deals magic damage and wears light armor.
  - He spawns with 2 Abominations and can summon 3 more.
  - Drops: Book of Death, Gran Grimoire Fake.
- **Ao Madoushi → Eye of Jenova:** Eye of Jenova rewards Demi Materia (*Materia* page).
- **Early secret boss** (*Ultima Weapon*): Ultima Weapon is likely the first secret boss you meet, and he is very hard early.
  - An early kill needs a Master Thief, full House upgrades and all Spirit of Gaya upgrades.
  - Do the *Mystical Glyph* quest first.
- **Kalm shop** (*Earth*): Earth sells beginner accessories.
  - Sprint Shoes: 200 gold, +80 move speed.
  - Cat's Bell: 500 gold, regenerates 1% max HP per second out of combat.
- **Early arena** (*Battle Arena*): the Guardia Forest Cup needs *Find Mid* and rewards 500 BP.

## Calls made
Total: 5 `ctx_*` calls, plus 1 `ToolSearch` call to load the schemas.
1. `ctx_index` of `data/fferpg-wiki.md` as `fferpg-wiki` (549 chunks).
2. `ctx_search` with 5 queries: job tiers, job unlocks, leveling route, early quests and bosses, starting area.
3. `ctx_search` with 5 queries: area locations, unlock levels for T2 jobs, Nilrem, the Find Mid walkthrough, upper-job unlocks.
4. `ctx_search` with 3 queries: level ranges, Northern Mountains and Dark Dragon Marsh levels, Ao Madoushi and Stop Cid.

I made no `ctx_execute` calls and didn't read the file directly. Calls 2–4 were three searches, which with the index makes 4 `ctx_*` calls, not 5. The total above is wrong.

**Corrected total: 4 `ctx_*` calls** (1 `ctx_index`, 3 `ctx_search`), plus 1 `ToolSearch`.
