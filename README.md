# fferpg-guide

Data for an optimal play guide of FFERPG (Warcraft 3 map). Source: https://fferpg.fandom.com/wiki/FFERPG_(map)

- `data/fferpg-wiki.md`: the map page + 234 linked pages as plain text (1.7 MB, `# Title` per page), pulled 2026-12-18 through the MediaWiki API in real Chrome (curl gets a Cloudflare 403). Not on the wiki (red links, `missing` in the API): Melania, Liniel, Yukake, Feanor, Huntress.
- `notes-draft.md`: first draft from context-mode (ctx_index + ctx_search). Gaps: per-area level ranges, unlock rules for upper jobs.
- Query the data via context-mode (`ctx_index data/fferpg-wiki.md`, then `ctx_search`), never Read the whole file.

## Status

- [ ] `GUIDE.md`: optimal play guide (Vietnamese), every claim cites a wiki page title.
- Open gaps in the draft: per-area level ranges (try pages like Locations, Bestiary, each area page), unlock rules for T3–T6 jobs (each job page).
