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

## Open: fast use of items in the 6 hero slots (e.g. drinking potions)
Goal: for the newest map version on **Reforged**, find the hotkeys, map commands (`-` commands) and any tools (WC3 Reforged inventory hotkey settings, Grid/custom keys, the map's custom hotkeys) for using items in the 6 hero slots quickly.
Sources, in order: the Discord server (search "hotkey", "inventory hotkey", "quickcast", "potion", "custom hotkeys"; channels question-and-answer, bugs-and-oddities, ptr-testing-discussion; pinned messages and changelogs), then `data/fferpg-wiki.md` page "Game Mechanics, and commands" (use ctx_execute, print only matches).
Done when: a short Vietnamese section is added to `GUIDE.md` (each fact citing a Discord message link/date or wiki page), the web data is regenerated in `~/Developer/web/dota-wiki` (`bun scripts/build-fferpg-guide.ts`, commit, push), and this file is updated.
