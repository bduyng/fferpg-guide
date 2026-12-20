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

## Open
- None.
